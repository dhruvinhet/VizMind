"""SQLite read-only connector."""

import sqlite3

from app.connectors.database import DatabaseConnector, translate_connection_error
from app.connectors.exceptions import ConfigurationError
from app.connectors.models import ConnectorMetadata, SQLiteConnection


class SQLiteConnector(DatabaseConnector[SQLiteConnection]):
    def validate(self) -> None:
        super().validate()
        if not self.configuration.path.is_file():
            raise ConfigurationError(
                f"SQLite database '{self.configuration.path}' does not exist",
                source_type=self.configuration.source_type,
            )

    def connect(self) -> None:
        self.validate()
        try:
            uri = f"{self.configuration.path.resolve().as_uri()}?mode=ro"
            self._connection = sqlite3.connect(uri, uri=True)
            self._connection.execute("PRAGMA query_only = ON")
            self._database_version = sqlite3.sqlite_version
            self._connected = True
        except Exception as error:
            raise translate_connection_error(
                error, source_type=self.configuration.source_type
            ) from error

    def metadata(self) -> ConnectorMetadata:
        metadata = super().metadata()
        return metadata.model_copy(
            update={
                "details": {
                    **metadata.details,
                    "path": str(self.configuration.path.resolve()),
                }
            }
        )
