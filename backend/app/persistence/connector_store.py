"""Repository for secret-free connector configurations."""

from collections.abc import Mapping
from datetime import UTC, datetime
from typing import cast

from pydantic import JsonValue

from app.connectors.models import ConnectorConfiguration
from app.persistence.exceptions import SecretPersistenceError
from app.persistence.models import PersistedConnectorConfiguration, SecretReference
from app.persistence.repository import Repository
from app.persistence.serializers import VersionedSerializer
from app.persistence.storage import Storage

_SENSITIVE_NAMES = (
    "authorization",
    "cookie",
    "credential",
    "password",
    "secret",
    "token",
    "api-key",
    "api_key",
)


class ConnectorRepository(Repository[PersistedConnectorConfiguration]):
    namespace = "connectors"
    kind = "connector_configuration"

    def __init__(
        self, storage: Storage, *, serializer: VersionedSerializer | None = None
    ) -> None:
        super().__init__(
            storage, PersistedConnectorConfiguration, serializer=serializer
        )

    def save(
        self,
        connector_id: str,
        configuration: ConnectorConfiguration,
        *,
        secret_references: Mapping[str, SecretReference] | None = None,
        saved_at: datetime | None = None,
    ) -> PersistedConnectorConfiguration:
        now = saved_at or datetime.now(UTC)
        existing = self._find(connector_id)
        references = dict(secret_references or {})
        safe_configuration = _secret_free_payload(configuration, references)
        record = PersistedConnectorConfiguration(
            connector_id=connector_id,
            source_type=configuration.source_type,
            configuration=safe_configuration,
            secret_references=references,
            created_at=existing.created_at if existing else now,
            updated_at=now,
        )
        self._save(record.connector_id, record)
        return record

    def get(self, connector_id: str) -> PersistedConnectorConfiguration:
        return self._get(connector_id)

    def list(self) -> tuple[PersistedConnectorConfiguration, ...]:
        return self._list()


def _secret_free_payload(
    configuration: ConnectorConfiguration,
    references: Mapping[str, SecretReference],
) -> dict[str, JsonValue]:
    payload = configuration.model_dump(mode="json")
    for field in tuple(payload):
        if _is_sensitive(field):
            _require_reference(field.lower(), references)
            del payload[field]
    for container_name in ("headers", "query_parameters"):
        container = payload.get(container_name)
        if not isinstance(container, dict):
            continue
        for name in tuple(container):
            if _is_sensitive(str(name)):
                reference_key = f"{container_name}.{str(name).lower()}"
                _require_reference(reference_key, references)
                del container[name]
    return cast(dict[str, JsonValue], payload)


def _is_sensitive(name: str) -> bool:
    normalized = name.lower().replace("_", "-")
    return any(token.replace("_", "-") in normalized for token in _SENSITIVE_NAMES)


def _require_reference(field: str, references: Mapping[str, SecretReference]) -> None:
    if field not in references:
        raise SecretPersistenceError(
            f"Sensitive connector field '{field}' requires a secret reference"
        )
