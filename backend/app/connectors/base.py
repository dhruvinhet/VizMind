"""Abstract connector contract and shared canonical Dataset construction."""

import hashlib
import json
from abc import ABC, abstractmethod
from datetime import UTC, datetime

from app.connectors.exceptions import ConnectionFailure, LoadFailure
from app.connectors.models import (
    ConnectionConfiguration,
    ConnectorMetadata,
    SourceType,
)
from app.data.dataset import Dataset, ImmutableTable
from app.data.inference import SchemaInferer
from app.data.metadata import DatasetMetadata
from app.data.profile import ProfileBuilder
from app.data.relationships import RelationshipDiscoverer
from app.data.types import ScalarValue, json_scalar, normalize_scalar


class DataConnector[ConfigurationT: ConnectionConfiguration](ABC):
    """Lifecycle required from every read-only structured data connector."""

    def __init__(self, configuration: ConfigurationT) -> None:
        self.configuration = configuration
        self._connected = False
        self._created_at = datetime.now(UTC)
        self._created_at = datetime.now(UTC)

    @abstractmethod
    def validate(self) -> None:
        """Validate configuration and source prerequisites without loading rows."""

    @abstractmethod
    def connect(self) -> None:
        """Open a read-only source connection."""

    @abstractmethod
    def load(self) -> Dataset:
        """Load source rows into the canonical immutable Dataset model."""

    @abstractmethod
    def disconnect(self) -> None:
        """Release any source resources idempotently."""

    @abstractmethod
    def metadata(self) -> ConnectorMetadata:
        """Return safe source-specific metadata without secrets."""

    def __enter__(self) -> "DataConnector[ConfigurationT]":
        self.validate()
        self.connect()
        return self

    def __exit__(self, *_: object) -> None:
        self.disconnect()

    def _require_connected(self) -> None:
        if not self._connected:
            raise ConnectionFailure(
                "Connector is not connected",
                source_type=self.configuration.source_type,
            )


def table_from_records(
    records: list[dict[str, object]], *, source_type: SourceType | None = None
) -> ImmutableTable:
    """Normalize ordered record objects into one immutable rectangular table."""
    if not records:
        raise LoadFailure("Source returned no records", source_type=source_type)
    columns: list[str] = []
    for record in records:
        for key in record:
            if not isinstance(key, str) or not key.strip():
                raise LoadFailure(
                    "Every source column must have a non-empty name",
                    source_type=source_type,
                )
            if key not in columns:
                columns.append(key)
    rows = tuple(
        tuple(normalize_scalar(record.get(column)) for column in columns)
        for record in records
    )
    return ImmutableTable(columns=tuple(columns), rows=rows)


def table_from_rows(
    columns: tuple[str, ...],
    rows: list[tuple[object, ...]],
    *,
    source_type: SourceType | None = None,
) -> ImmutableTable:
    """Normalize DB-API/columnar rows without changing their values."""
    if not columns or len(set(columns)) != len(columns):
        raise LoadFailure(
            "Source columns must be non-empty and unique", source_type=source_type
        )
    if not rows:
        raise LoadFailure("Source returned no records", source_type=source_type)
    normalized: tuple[tuple[ScalarValue, ...], ...] = tuple(
        tuple(normalize_scalar(value) for value in row) for row in rows
    )
    return ImmutableTable(columns=columns, rows=normalized)


def build_canonical_dataset(
    name: str,
    table: ImmutableTable,
    *,
    source_type: SourceType,
    created_at: datetime | None = None,
    source_checksum: str | None = None,
    source_size: int | None = None,
) -> Dataset:
    """Run canonical inference while preserving real connector provenance."""
    serialized = json.dumps(
        {
            "columns": list(table.columns),
            "rows": [[json_scalar(value) for value in row] for row in table.rows],
        },
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    checksum = source_checksum or hashlib.sha256(serialized).hexdigest()
    inference = SchemaInferer().infer(table)
    profile = ProfileBuilder().build(table, inference)
    dataset_id = f"ds_{hashlib.sha256(f'{checksum}::1.0'.encode()).hexdigest()[:24]}"
    relationships = RelationshipDiscoverer().discover(
        dataset_id, table, inference.schema
    )
    return Dataset(
        dataset_id=dataset_id,
        name=name,
        source_type=source_type.value,
        row_count=table.row_count,
        column_count=table.column_count,
        columns=inference.schema.columns,
        schema=inference.schema,
        profile=profile,
        relationships=relationships,
        metadata=DatasetMetadata(
            created_at=created_at or datetime.now(UTC),
            loader=source_type.value,
            format=source_type.value,
            checksum=checksum,
            file_size=source_size if source_size is not None else len(serialized),
            encoding="utf-8" if source_type is SourceType.REST else None,
        ),
        raw_dataframe=table,
    )
