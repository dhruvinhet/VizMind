"""PostgreSQL connector using a server-enforced read-only session."""

from typing import Any

from app.connectors.database import DatabaseConnector, translate_connection_error
from app.connectors.exceptions import ConfigurationError
from app.connectors.models import ConnectorMetadata, PostgresConnection


class PostgresConnector(DatabaseConnector[PostgresConnection]):
    def connect(self) -> None:
        self.validate()
        try:
            import psycopg
        except ImportError as error:
            raise ConfigurationError(
                "PostgreSQL driver is not installed",
                source_type=self.configuration.source_type,
            ) from error
        try:
            self._connection = psycopg.connect(
                host=self.configuration.host,
                port=self.configuration.port,
                dbname=self.configuration.database,
                user=self.configuration.username,
                password=self.configuration.password.get_secret_value(),
                sslmode=self.configuration.sslmode,
                options="-c default_transaction_read_only=on",
                connect_timeout=10,
            )
            cursor: Any = self._connection.cursor()
            cursor.execute("SHOW server_version")
            self._database_version = str(cursor.fetchone()[0])
            cursor.close()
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
                    "host": self.configuration.host,
                    "port": self.configuration.port,
                    "database": self.configuration.database,
                    "sslmode": self.configuration.sslmode,
                }
            }
        )
