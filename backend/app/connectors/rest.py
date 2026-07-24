"""Read-only REST JSON API connector."""

from collections.abc import Callable
from ipaddress import ip_address
from urllib.parse import urlparse

import httpx

from app.connectors.base import (
    DataConnector,
    build_canonical_dataset,
    table_from_records,
)
from app.connectors.exceptions import (
    AuthenticationFailure,
    ConnectionFailure,
    LoadFailure,
)
from app.connectors.models import ConnectorMetadata, RestConnection, SourceType
from app.data.dataset import Dataset

_SAFE_HEADER_VALUES = {"accept", "content-type", "user-agent"}
_BLOCKED_HOSTNAMES = {"localhost", "localhost.localdomain", "metadata.google.internal"}


class RestConnector(DataConnector[RestConnection]):
    """Fetch one JSON document with GET and normalize its record collection."""

    def __init__(
        self,
        configuration: RestConnection,
        *,
        client_factory: Callable[..., httpx.Client] = httpx.Client,
    ) -> None:
        super().__init__(configuration)
        self._client_factory = client_factory
        self._client: httpx.Client | None = None
        self._status_code: int | None = None
        self._content_type: str | None = None

    def validate(self) -> None:
        if self.configuration.endpoint.scheme not in {"http", "https"}:
            raise ConnectionFailure(
                "REST endpoint must use HTTP or HTTPS",
                source_type=self.configuration.source_type,
            )
        _validate_public_endpoint(
            str(self.configuration.endpoint),
            allow_private=self.configuration.allow_private_networks,
        )

    def connect(self) -> None:
        self.validate()
        try:
            self._client = self._client_factory(
                timeout=self.configuration.timeout_seconds,
                verify=self.configuration.verify_tls,
                follow_redirects=False,
            )
            self._connected = True
        except Exception as error:
            raise ConnectionFailure(
                "REST client could not be created",
                source_type=self.configuration.source_type,
                details=(type(error).__name__,),
            ) from error

    def load(self) -> Dataset:
        self._require_connected()
        if self._client is None:
            raise ConnectionFailure(
                "REST client is unavailable",
                source_type=self.configuration.source_type,
            )
        try:
            response = self._client.get(
                str(self.configuration.endpoint),
                headers=self.configuration.headers,
                params=self.configuration.query_parameters,
            )
            self._status_code = response.status_code
            self._content_type = response.headers.get("content-type")
            if response.status_code in {401, 403}:
                raise AuthenticationFailure(
                    "REST API authentication failed",
                    source_type=self.configuration.source_type,
                )
            response.raise_for_status()
            if 300 <= response.status_code < 400:
                raise ConnectionFailure(
                    "REST redirects are disabled to prevent endpoint confusion",
                    source_type=self.configuration.source_type,
                )
            if len(response.content) > self.configuration.max_response_bytes:
                raise LoadFailure(
                    "REST response exceeded the configured byte limit",
                    source_type=self.configuration.source_type,
                )
            content_type = (self._content_type or "").partition(";")[0].lower()
            if content_type not in {"application/json", "text/json"}:
                raise LoadFailure(
                    "REST API must return a JSON content type",
                    source_type=self.configuration.source_type,
                )
            payload: object = response.json()
            selected = self._select_records(payload)
            if not isinstance(selected, list) or not all(
                isinstance(item, dict) for item in selected
            ):
                raise LoadFailure(
                    "REST JSON must resolve to an array of objects",
                    source_type=self.configuration.source_type,
                )
            records = [dict(item) for item in selected]
            if len(records) > self.configuration.max_records:
                raise LoadFailure(
                    "REST response exceeded the configured record limit",
                    source_type=self.configuration.source_type,
                )
            name = self._source_name()
            return build_canonical_dataset(
                name,
                table_from_records(records, source_type=self.configuration.source_type),
                source_type=self.configuration.source_type,
                created_at=self._created_at,
                source_size=len(response.content),
            )
        except (AuthenticationFailure, LoadFailure):
            raise
        except httpx.HTTPError as error:
            raise ConnectionFailure(
                "REST API request failed",
                source_type=self.configuration.source_type,
                details=(type(error).__name__,),
            ) from error
        except ValueError as error:
            raise LoadFailure(
                "REST API returned invalid JSON",
                source_type=self.configuration.source_type,
                details=(type(error).__name__,),
            ) from error

    def disconnect(self) -> None:
        if self._client is not None:
            self._client.close()
        self._client = None
        self._connected = False

    def metadata(self) -> ConnectorMetadata:
        safe_headers = {
            key: (value if key.lower() in _SAFE_HEADER_VALUES else "<redacted>")
            for key, value in sorted(
                self.configuration.headers.items(), key=lambda item: item[0].lower()
            )
        }
        return ConnectorMetadata(
            source_type=self.configuration.source_type,
            connected=self._connected,
            details={
                "endpoint": str(self.configuration.endpoint),
                "http_method": "GET",
                "headers_used": safe_headers,
                "records_path": self.configuration.records_path,
                "status_code": self._status_code,
                "content_type": self._content_type,
            },
        )

    def _select_records(self, payload: object) -> object:
        current = payload
        if self.configuration.records_path:
            for key in self.configuration.records_path.split("."):
                if not isinstance(current, dict) or key not in current:
                    raise LoadFailure(
                        f"REST records_path key '{key}' was not found",
                        source_type=self.configuration.source_type,
                    )
                current = current[key]
        return current

    def _source_name(self) -> str:
        parsed = urlparse(str(self.configuration.endpoint))
        return parsed.path.rstrip("/").rsplit("/", maxsplit=1)[-1] or parsed.netloc


def _validate_public_endpoint(url: str, *, allow_private: bool) -> None:
    if allow_private:
        return
    host = (urlparse(url).hostname or "").rstrip(".").casefold()
    if host in _BLOCKED_HOSTNAMES or host.endswith((".local", ".internal")):
        raise ConnectionFailure(
            "REST endpoint targets a private or local network",
            source_type=SourceType.REST,
        )
    try:
        address = ip_address(host)
    except ValueError:
        return
    if not address.is_global:
        raise ConnectionFailure(
            "REST endpoint targets a private or local network",
            source_type=SourceType.REST,
        )
