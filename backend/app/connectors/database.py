"""Shared read-only DB-API behavior for relational connectors."""

from abc import abstractmethod
from typing import Any

from app.connectors.base import DataConnector, build_canonical_dataset, table_from_rows
from app.connectors.exceptions import (
    AuthenticationFailure,
    ConnectionFailure,
    LoadFailure,
)
from app.connectors.models import ConnectorMetadata, DatabaseConnection, SourceType
from app.data.dataset import Dataset


class DatabaseConnector[ConfigurationT: DatabaseConnection](
    DataConnector[ConfigurationT]
):
    """Execute one generated SELECT through a private read-only connection."""

    quote_character = '"'

    def __init__(self, configuration: ConfigurationT) -> None:
        super().__init__(configuration)
        self._connection: Any | None = None
        self._database_version: str | None = None

    def validate(self) -> None:
        # Pydantic has already constrained table/schema to safe identifiers.
        if not self.configuration.table:
            raise ConnectionFailure(
                "A source table is required",
                source_type=self.configuration.source_type,
            )

    @abstractmethod
    def connect(self) -> None:
        """Open the vendor-specific read-only DB-API connection."""

    def load(self) -> Dataset:
        self._require_connected()
        if self._connection is None:
            raise ConnectionFailure(
                "Database connection is unavailable",
                source_type=self.configuration.source_type,
            )
        cursor: Any | None = None
        try:
            cursor = self._connection.cursor()
            cursor.execute(self._select_statement())
            columns = tuple(str(item[0]) for item in cursor.description or ())
            rows = [
                tuple(row) for row in cursor.fetchmany(self.configuration.row_limit + 1)
            ]
            if len(rows) > self.configuration.row_limit:
                raise LoadFailure(
                    "Relational source exceeded the configured row limit",
                    source_type=self.configuration.source_type,
                )
            table = table_from_rows(
                columns, rows, source_type=self.configuration.source_type
            )
            return build_canonical_dataset(
                self.configuration.table,
                table,
                source_type=self.configuration.source_type,
                created_at=self._created_at,
            )
        except (ConnectionFailure, LoadFailure):
            raise
        except Exception as error:
            raise LoadFailure(
                "Relational source could not be loaded",
                source_type=self.configuration.source_type,
                details=(type(error).__name__,),
            ) from error
        finally:
            if cursor is not None:
                cursor.close()

    def disconnect(self) -> None:
        if self._connection is not None:
            self._connection.close()
        self._connection = None
        self._connected = False

    def metadata(self) -> ConnectorMetadata:
        details = {
            "database_version": self._database_version,
            "table_name": self.configuration.table,
            "schema_name": self.configuration.schema_name,
            "row_limit": self.configuration.row_limit,
            "access_mode": "read_only",
        }
        return ConnectorMetadata(
            source_type=self.configuration.source_type,
            connected=self._connected,
            details=details,
        )

    def _select_statement(self) -> str:
        parts = [self.configuration.table]
        if self.configuration.schema_name:
            parts.insert(0, self.configuration.schema_name)
        quoted = ".".join(self._quote(part) for part in parts)
        return f"SELECT * FROM {quoted} ORDER BY 1 LIMIT {self.configuration.row_limit}"

    def _quote(self, identifier: str) -> str:
        return f"{self.quote_character}{identifier}{self.quote_character}"


def translate_connection_error(
    error: Exception, *, source_type: SourceType
) -> ConnectionFailure:
    """Translate vendor exceptions without exposing credentials or raw messages."""
    text = str(error).lower()
    if any(token in text for token in ("auth", "password", "login", "access denied")):
        return AuthenticationFailure(
            "Database authentication failed",
            source_type=source_type,
            details=(type(error).__name__,),
        )
    return ConnectionFailure(
        "Database connection failed",
        source_type=source_type,
        details=(type(error).__name__,),
    )
