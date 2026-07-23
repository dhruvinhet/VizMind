"""Structured connector failures with safe serializable context."""

from typing import Any

from app.connectors.models import SourceType


class ConnectorError(Exception):
    """Base error raised at the enterprise connector boundary."""

    code = "connector_error"

    def __init__(
        self,
        message: str,
        *,
        source_type: SourceType | None = None,
        details: tuple[str, ...] = (),
    ) -> None:
        super().__init__(message)
        self.message = message
        self.source_type = source_type
        self.details = details

    def as_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "message": self.message,
            "source_type": self.source_type.value if self.source_type else None,
            "details": list(self.details),
        }


class ConfigurationError(ConnectorError):
    code = "configuration_error"


class ConnectionFailure(ConnectorError):  # noqa: N818 - sprint contract name
    code = "connection_failure"


class AuthenticationFailure(ConnectionFailure):
    code = "authentication_failure"


class UnsupportedSource(ConnectorError):  # noqa: N818 - sprint contract name
    code = "unsupported_source"


class LoadFailure(ConnectorError):  # noqa: N818 - sprint contract name
    code = "load_failure"
