"""MySQL connector using a read-only transaction."""

from typing import Any

from app.connectors.database import DatabaseConnector, translate_connection_error
from app.connectors.exceptions import ConfigurationError
from app.connectors.models import ConnectorMetadata, MySQLConnection


class MySQLConnector(DatabaseConnector[MySQLConnection]):
    quote_character = "`"

    def connect(self) -> None:
        self.validate()
        try:
            import pymysql  # type: ignore[import-untyped]
        except ImportError as error:
            raise ConfigurationError(
                "MySQL driver is not installed",
                source_type=self.configuration.source_type,
            ) from error
        try:
            self._connection = pymysql.connect(
                host=self.configuration.host,
                port=self.configuration.port,
                database=self.configuration.database,
                user=self.configuration.username,
                password=self.configuration.password.get_secret_value(),
                charset=self.configuration.charset,
                autocommit=False,
                connect_timeout=10,
                read_timeout=60,
            )
            cursor: Any = self._connection.cursor()
            cursor.execute("SET SESSION TRANSACTION READ ONLY")
            cursor.execute("SELECT VERSION()")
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
                    "charset": self.configuration.charset,
                }
            }
        )
