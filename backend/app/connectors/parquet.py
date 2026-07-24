"""Parquet connector backed by PyArrow's read-only file API."""

import hashlib
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.connectors.base import (
    DataConnector,
    build_canonical_dataset,
    table_from_records,
)
from app.connectors.exceptions import ConfigurationError, LoadFailure
from app.connectors.models import ConnectorMetadata, ParquetConnection
from app.data.dataset import Dataset


class ParquetConnector(DataConnector[ParquetConnection]):
    def __init__(self, configuration: ParquetConnection) -> None:
        super().__init__(configuration)
        self._parquet_file: Any | None = None
        self._schema: str | None = None
        self._row_groups: int | None = None
        self._row_count: int | None = None

    def validate(self) -> None:
        if not self.configuration.path.is_file():
            raise ConfigurationError(
                f"Parquet file '{self.configuration.path}' does not exist",
                source_type=self.configuration.source_type,
            )
        if self.configuration.path.suffix.lower() not in {".parquet", ".pq"}:
            raise ConfigurationError(
                "Parquet connector requires a .parquet or .pq file",
                source_type=self.configuration.source_type,
            )

    def connect(self) -> None:
        self.validate()
        try:
            import pyarrow.parquet as parquet  # type: ignore[import-untyped]
        except ImportError as error:
            raise ConfigurationError(
                "PyArrow is not installed",
                source_type=self.configuration.source_type,
            ) from error
        try:
            self._parquet_file = parquet.ParquetFile(self.configuration.path)
            self._schema = str(self._parquet_file.schema_arrow)
            self._row_groups = self._parquet_file.num_row_groups
            self._row_count = self._parquet_file.metadata.num_rows
            self._connected = True
        except Exception as error:
            raise LoadFailure(
                "Parquet metadata could not be read",
                source_type=self.configuration.source_type,
                details=(type(error).__name__,),
            ) from error

    def load(self) -> Dataset:
        self._require_connected()
        if self._parquet_file is None:
            raise LoadFailure(
                "Parquet source is unavailable",
                source_type=self.configuration.source_type,
            )
        try:
            records: list[dict[str, object]] = []
            for batch in self._parquet_file.iter_batches(
                batch_size=min(10_000, self.configuration.row_limit),
                columns=self.configuration.columns,
            ):
                remaining = self.configuration.row_limit - len(records)
                records.extend(
                    dict(record) for record in batch.slice(0, remaining).to_pylist()
                )
                if len(records) >= self.configuration.row_limit:
                    break
            normalized = table_from_records(
                records, source_type=self.configuration.source_type
            )
            source_stat = self.configuration.path.stat()
            return build_canonical_dataset(
                self.configuration.path.stem,
                normalized,
                source_type=self.configuration.source_type,
                created_at=datetime.fromtimestamp(source_stat.st_mtime, UTC),
                source_checksum=_file_checksum(self.configuration.path),
                source_size=source_stat.st_size,
            )
        except LoadFailure:
            raise
        except Exception as error:
            raise LoadFailure(
                "Parquet records could not be loaded",
                source_type=self.configuration.source_type,
                details=(type(error).__name__,),
            ) from error

    def disconnect(self) -> None:
        self._parquet_file = None
        self._connected = False

    def metadata(self) -> ConnectorMetadata:
        checksum = None
        if self.configuration.path.is_file():
            checksum = _file_checksum(self.configuration.path)
        return ConnectorMetadata(
            source_type=self.configuration.source_type,
            connected=self._connected,
            details={
                "path": str(self.configuration.path.resolve()),
                "checksum": checksum,
                "parquet_schema": self._schema,
                "row_groups": self._row_groups,
                "row_count": self._row_count,
                "selected_columns": list(self.configuration.columns)
                if self.configuration.columns
                else None,
            },
        )


def _file_checksum(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
