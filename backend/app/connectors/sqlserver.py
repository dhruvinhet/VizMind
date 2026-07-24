"""SQL Server connector using ApplicationIntent=ReadOnly."""

from app.connectors.database import DatabaseConnector, translate_connection_error
from app.connectors.exceptions import ConfigurationError
from app.connectors.models import ConnectorMetadata, SqlServerConnection


class SqlServerConnector(DatabaseConnector[SqlServerConnection]):
    quote_character = "["

    def connect(self) -> None:
        self.validate()
        try:
            import pyodbc  # type: ignore[import-not-found]
        except ImportError as error:
            raise ConfigurationError(
                "SQL Server ODBC driver is not installed",
                source_type=self.configuration.source_type,
            ) from error
        try:
            trust = "yes" if self.configuration.trust_server_certificate else "no"
            encrypt = "yes" if self.configuration.encrypt else "no"
            connection_string = (
                f"DRIVER={{{self.configuration.driver}}};"
                f"SERVER={self.configuration.host},{self.configuration.port};"
                f"DATABASE={self.configuration.database};"
                f"UID={self.configuration.username};"
                f"PWD={self.configuration.password.get_secret_value()};"
                f"Encrypt={encrypt};TrustServerCertificate={trust};"
                "ApplicationIntent=ReadOnly;"
            )
            self._connection = pyodbc.connect(
                connection_string, timeout=10, autocommit=False
            )
            cursor = self._connection.cursor()
            cursor.execute(
                "SELECT CAST(SERVERPROPERTY('ProductVersion') AS VARCHAR(128))"
            )
            self._database_version = str(cursor.fetchone()[0])
            cursor.close()
            self._connected = True
        except Exception as error:
            raise translate_connection_error(
                error, source_type=self.configuration.source_type
            ) from error

    def _quote(self, identifier: str) -> str:
        return f"[{identifier}]"

    def _select_statement(self) -> str:
        statement = super()._select_statement().split(" LIMIT ", maxsplit=1)[0]
        statement = statement.rsplit(" ORDER BY 1", maxsplit=1)[0]
        return (
            statement.replace(
                "SELECT *", f"SELECT TOP {self.configuration.row_limit} *", 1
            )
            + " ORDER BY 1"
        )

    def metadata(self) -> ConnectorMetadata:
        metadata = super().metadata()
        return metadata.model_copy(
            update={
                "details": {
                    **metadata.details,
                    "host": self.configuration.host,
                    "port": self.configuration.port,
                    "database": self.configuration.database,
                    "driver": self.configuration.driver,
                    "encrypted": self.configuration.encrypt,
                }
            }
        )
