"""Strongly typed enterprise connector configuration and metadata models."""

from enum import StrEnum
from pathlib import Path
from typing import Annotated, Literal

from pydantic import (
    AnyHttpUrl,
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    SecretStr,
    StringConstraints,
    field_validator,
)

NonEmptyString = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Identifier = Annotated[
    str,
    StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z_][A-Za-z0-9_$]*$"),
]


class SourceType(StrEnum):
    """Sources understood by the Sprint 11 connector registry."""

    CSV = "csv"
    EXCEL = "excel"
    JSON = "json"
    POSTGRES = "postgres"
    MYSQL = "mysql"
    SQLITE = "sqlite"
    SQLSERVER = "sqlserver"
    REST = "rest"
    PARQUET = "parquet"


class ConnectionConfiguration(BaseModel):
    """Immutable base for all connector configurations."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_type: SourceType


class CSVConnection(ConnectionConfiguration):
    source_type: Literal[SourceType.CSV] = SourceType.CSV
    path: Path
    encoding: NonEmptyString = "utf-8"


class ExcelConnection(ConnectionConfiguration):
    source_type: Literal[SourceType.EXCEL] = SourceType.EXCEL
    path: Path
    sheet_name: str | None = None


class JSONConnection(ConnectionConfiguration):
    source_type: Literal[SourceType.JSON] = SourceType.JSON
    path: Path
    encoding: NonEmptyString = "utf-8"


class ParquetConnection(ConnectionConfiguration):
    source_type: Literal[SourceType.PARQUET] = SourceType.PARQUET
    path: Path
    columns: tuple[NonEmptyString, ...] | None = None
    row_limit: int = Field(default=100_000, ge=1, le=1_000_000)


class DatabaseConnection(ConnectionConfiguration):
    """Common read-only relational source selection."""

    table: Identifier
    schema_name: Identifier | None = None
    row_limit: int = Field(default=10_000, ge=1, le=100_000)


class PostgresConnection(DatabaseConnection):
    source_type: Literal[SourceType.POSTGRES] = SourceType.POSTGRES
    host: NonEmptyString
    port: int = Field(default=5432, ge=1, le=65535)
    database: NonEmptyString
    username: NonEmptyString
    password: SecretStr
    sslmode: Literal[
        "disable", "allow", "prefer", "require", "verify-ca", "verify-full"
    ] = "require"


class MySQLConnection(DatabaseConnection):
    source_type: Literal[SourceType.MYSQL] = SourceType.MYSQL
    host: NonEmptyString
    port: int = Field(default=3306, ge=1, le=65535)
    database: NonEmptyString
    username: NonEmptyString
    password: SecretStr
    charset: NonEmptyString = "utf8mb4"


class SQLiteConnection(DatabaseConnection):
    source_type: Literal[SourceType.SQLITE] = SourceType.SQLITE
    path: Path


class SqlServerConnection(DatabaseConnection):
    source_type: Literal[SourceType.SQLSERVER] = SourceType.SQLSERVER
    host: NonEmptyString
    port: int = Field(default=1433, ge=1, le=65535)
    database: NonEmptyString
    username: NonEmptyString
    password: SecretStr
    driver: NonEmptyString = "ODBC Driver 18 for SQL Server"
    encrypt: bool = True
    trust_server_certificate: bool = False

    @field_validator("driver")
    @classmethod
    def validate_driver(cls, value: str) -> str:
        if any(character in value for character in ";{}\r\n"):
            raise ValueError("driver contains unsafe connection-string characters")
        return value


class RestConnection(ConnectionConfiguration):
    source_type: Literal[SourceType.REST] = SourceType.REST
    endpoint: AnyHttpUrl
    headers: dict[NonEmptyString, NonEmptyString] = Field(default_factory=dict)
    query_parameters: dict[NonEmptyString, NonEmptyString] = Field(default_factory=dict)
    records_path: str | None = None
    timeout_seconds: float = Field(default=30.0, gt=0.0, le=300.0)
    verify_tls: bool = True
    allow_private_networks: bool = False
    max_response_bytes: int = Field(default=10 * 1024 * 1024, ge=1024)
    max_records: int = Field(default=100_000, ge=1, le=1_000_000)

    @field_validator("records_path")
    @classmethod
    def validate_records_path(cls, value: str | None) -> str | None:
        if value is None:
            return None
        parts = value.split(".")
        if not parts or any(not part.strip() for part in parts):
            raise ValueError("records_path must contain non-empty dot-separated keys")
        return value


type ConnectorConfiguration = (
    CSVConnection
    | ExcelConnection
    | JSONConnection
    | ParquetConnection
    | PostgresConnection
    | MySQLConnection
    | SQLiteConnection
    | SqlServerConnection
    | RestConnection
)


class ConnectorMetadata(BaseModel):
    """Immutable, JSON-safe source metadata kept outside the Dataset model."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_type: SourceType
    connected: bool
    details: dict[str, JsonValue] = Field(default_factory=dict)
