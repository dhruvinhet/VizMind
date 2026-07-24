"""Sprint 11 enterprise connector contract and integration tests."""

import json
import sqlite3
from pathlib import Path

import httpx
import pyarrow as pa  # type: ignore[import-untyped]
import pyarrow.parquet as pq  # type: ignore[import-untyped]
import pytest
from pydantic import ValidationError

from app.connectors import (
    ConnectorFactory,
    ConnectorRegistry,
    CSVConnection,
    CSVConnector,
    ParquetConnection,
    ParquetConnector,
    RestConnection,
    RestConnector,
    SourceType,
    SQLiteConnection,
    SQLiteConnector,
    create_default_registry,
)
from app.connectors.exceptions import (
    AuthenticationFailure,
    ConfigurationError,
    ConnectionFailure,
    UnsupportedSource,
)
from app.data.dataset import Dataset


def _sqlite_database(path: Path) -> None:
    connection = sqlite3.connect(path)
    connection.execute("CREATE TABLE sales (region TEXT, amount INTEGER)")
    connection.executemany(
        "INSERT INTO sales VALUES (?, ?)",
        (("EMEA", 120), ("APAC", 90), ("AMER", 110)),
    )
    connection.commit()
    connection.close()


def test_default_registry_resolves_every_supported_connector() -> None:
    registry = create_default_registry()

    assert registry.supported_sources() == tuple(sorted(SourceType, key=str))
    assert registry.resolve(SourceType.SQLITE) is SQLiteConnector
    assert registry.resolve(SourceType.REST) is RestConnector
    assert registry.resolve(SourceType.PARQUET) is ParquetConnector


def test_registry_prevents_duplicates_and_translates_missing_sources() -> None:
    registry = ConnectorRegistry()
    registry.register(SourceType.CSV, CSVConnector)

    with pytest.raises(ConfigurationError) as duplicate:
        registry.register(SourceType.CSV, CSVConnector)
    assert duplicate.value.code == "configuration_error"

    with pytest.raises(UnsupportedSource) as missing:
        registry.resolve(SourceType.SQLITE)
    assert missing.value.as_dict()["source_type"] == "sqlite"


def test_factory_resolves_from_configuration(tmp_path: Path) -> None:
    database = tmp_path / "factory.db"
    _sqlite_database(database)
    factory = ConnectorFactory(create_default_registry())

    connector = factory.create(SQLiteConnection(path=database, table="sales"))

    assert isinstance(connector, SQLiteConnector)
    assert connector.configuration.source_type is SourceType.SQLITE


def test_connection_configuration_rejects_unsafe_identifiers(tmp_path: Path) -> None:
    with pytest.raises(ValidationError):
        SQLiteConnection(path=tmp_path / "source.db", table="sales; DROP TABLE sales")


def test_sqlite_connector_loads_canonical_dataset_read_only(tmp_path: Path) -> None:
    database = tmp_path / "sales.db"
    _sqlite_database(database)
    connector = SQLiteConnector(SQLiteConnection(path=database, table="sales"))

    with connector:
        first = connector.load()
        second = connector.load()
        metadata = connector.metadata()

    assert isinstance(first, Dataset)
    assert first == second
    assert first.raw_dataframe.columns == ("region", "amount")
    assert first.raw_dataframe.rows[0] == ("AMER", 110)
    assert first.source_type == "sqlite"
    assert first.metadata.loader == "sqlite"
    assert metadata.details["table_name"] == "sales"
    assert metadata.details["access_mode"] == "read_only"
    assert metadata.details["database_version"] == sqlite3.sqlite_version
    assert connector.metadata().connected is False


def test_connector_requires_explicit_connection(tmp_path: Path) -> None:
    database = tmp_path / "disconnected.db"
    _sqlite_database(database)
    connector = SQLiteConnector(SQLiteConnection(path=database, table="sales"))

    with pytest.raises(ConnectionFailure) as error:
        connector.load()
    assert error.value.code == "connection_failure"


def test_rest_connector_uses_mocked_get_and_filters_secret_metadata() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.headers["authorization"] == "Bearer secret"
        return httpx.Response(
            200,
            json={"payload": {"rows": [{"region": "EMEA", "sales": 120}]}},
            headers={"content-type": "application/json"},
        )

    transport = httpx.MockTransport(handler)

    def client_factory(**_: object) -> httpx.Client:
        return httpx.Client(
            transport=transport,
            timeout=30.0,
            follow_redirects=True,
        )

    connector = RestConnector(
        RestConnection(
            endpoint="https://data.example.test/v1/sales",
            headers={"Authorization": "Bearer secret", "X-Trace": "trace-1"},
            records_path="payload.rows",
        ),
        client_factory=client_factory,
    )

    with connector:
        dataset = connector.load()
        metadata = connector.metadata()

    assert isinstance(dataset, Dataset)
    assert dataset.raw_dataframe.rows == (("EMEA", 120),)
    assert metadata.details["headers_used"] == {
        "Authorization": "<redacted>",
        "X-Trace": "<redacted>",
    }
    assert dataset.source_type == "rest"
    assert dataset.metadata.loader == "rest"
    assert dataset.metadata.format == "rest"
    assert "secret" not in json.dumps(metadata.model_dump(mode="json"))
    assert metadata.details["status_code"] == 200


def test_rest_authentication_error_is_structured() -> None:
    transport = httpx.MockTransport(
        lambda _: httpx.Response(401, json={"message": "unauthorized"})
    )

    def client_factory(**_: object) -> httpx.Client:
        return httpx.Client(transport=transport)

    connector = RestConnector(
        RestConnection(endpoint="https://data.example.test/private"),
        client_factory=client_factory,
    )
    connector.connect()
    with pytest.raises(AuthenticationFailure) as error:
        connector.load()
    connector.disconnect()

    assert error.value.as_dict() == {
        "code": "authentication_failure",
        "message": "REST API authentication failed",
        "source_type": "rest",
        "details": [],
    }


def test_parquet_connector_loads_dataset_and_schema_metadata(tmp_path: Path) -> None:
    source = tmp_path / "sales.parquet"
    table = pa.table({"region": ["EMEA", "APAC"], "sales": [120, 90]})
    pq.write_table(table, source)
    connector = ParquetConnector(ParquetConnection(path=source))

    with connector:
        dataset = connector.load()
        metadata = connector.metadata()

    assert isinstance(dataset, Dataset)
    assert dataset.raw_dataframe.columns == ("region", "sales")
    assert dataset.raw_dataframe.rows == (("EMEA", 120), ("APAC", 90))
    assert "region: string" in str(metadata.details["parquet_schema"])
    assert metadata.details["row_count"] == 2
    assert len(str(metadata.details["checksum"])) == 64


def test_csv_wrapper_preserves_frozen_dataset_pipeline_and_checksum(
    tmp_path: Path,
) -> None:
    source = tmp_path / "sales.csv"
    source.write_text("region,sales\nEMEA,120\nAPAC,90\n", encoding="utf-8")
    connector = CSVConnector(CSVConnection(path=source))

    with connector:
        dataset = connector.load()
        metadata = connector.metadata()

    assert isinstance(dataset, Dataset)
    assert dataset.source_type == "csv"
    assert dataset.metadata.checksum == metadata.details["checksum"]
    assert metadata.details["encoding"] == "utf-8"
