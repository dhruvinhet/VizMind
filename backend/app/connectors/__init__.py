"""Enterprise structured data connectors for canonical Dataset ingestion."""

from app.connectors.base import DataConnector
from app.connectors.csv import CSVConnector
from app.connectors.excel import ExcelConnector
from app.connectors.factory import ConnectorFactory
from app.connectors.json import JSONConnector
from app.connectors.models import (
    ConnectorConfiguration,
    ConnectorMetadata,
    CSVConnection,
    ExcelConnection,
    JSONConnection,
    MySQLConnection,
    ParquetConnection,
    PostgresConnection,
    RestConnection,
    SourceType,
    SQLiteConnection,
    SqlServerConnection,
)
from app.connectors.mysql import MySQLConnector
from app.connectors.parquet import ParquetConnector
from app.connectors.postgres import PostgresConnector
from app.connectors.registry import ConnectorRegistry
from app.connectors.rest import RestConnector
from app.connectors.sqlite import SQLiteConnector
from app.connectors.sqlserver import SqlServerConnector


def create_default_registry() -> ConnectorRegistry:
    """Build a fresh registry containing all Sprint 11 connectors."""
    registry = ConnectorRegistry()
    registry.register(SourceType.CSV, CSVConnector)
    registry.register(SourceType.EXCEL, ExcelConnector)
    registry.register(SourceType.JSON, JSONConnector)
    registry.register(SourceType.POSTGRES, PostgresConnector)
    registry.register(SourceType.MYSQL, MySQLConnector)
    registry.register(SourceType.SQLITE, SQLiteConnector)
    registry.register(SourceType.SQLSERVER, SqlServerConnector)
    registry.register(SourceType.REST, RestConnector)
    registry.register(SourceType.PARQUET, ParquetConnector)
    return registry


__all__ = [
    "CSVConnection",
    "CSVConnector",
    "ConnectorConfiguration",
    "ConnectorFactory",
    "ConnectorMetadata",
    "ConnectorRegistry",
    "DataConnector",
    "ExcelConnection",
    "ExcelConnector",
    "JSONConnection",
    "JSONConnector",
    "MySQLConnection",
    "MySQLConnector",
    "ParquetConnection",
    "ParquetConnector",
    "PostgresConnection",
    "PostgresConnector",
    "RestConnection",
    "RestConnector",
    "SQLiteConnection",
    "SQLiteConnector",
    "SourceType",
    "SqlServerConnection",
    "SqlServerConnector",
    "create_default_registry",
]
