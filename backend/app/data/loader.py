"""Deterministic CSV, Excel, and JSON loaders."""

import codecs
import csv
import hashlib
import json
import unicodedata
import zipfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from app.data.dataset import ImmutableTable
from app.data.exceptions import (
    CorruptedExcelError,
    DataIntelligenceError,
    DataIssue,
    DuplicateColumnsError,
    EmptyDatasetError,
    InvalidEncodingError,
    MalformedDataError,
    UnsupportedFileTypeError,
)
from app.data.types import ScalarValue, normalize_scalar


@dataclass(frozen=True, slots=True)
class LoadedTable:
    """Common immutable output produced by every source loader."""

    name: str
    source_type: Literal["csv", "excel", "json", "parquet"]
    format: Literal["csv", "xlsx", "json", "parquet"]
    table: ImmutableTable
    checksum: str
    file_size: int
    modified_at: datetime
    encoding: str | None
    sheet_name: str | None
    loader: Literal["csv", "excel", "json", "parquet"]


@dataclass(frozen=True, slots=True)
class DataLoadLimits:
    """Hard resource budgets enforced before immutable materialization."""

    max_file_bytes: int = 25 * 1024 * 1024
    max_rows: int = 100_000
    max_columns: int = 500
    max_cells: int = 5_000_000
    max_cell_characters: int = 1_000_000
    max_xlsx_entries: int = 10_000
    max_xlsx_expanded_bytes: int = 250 * 1024 * 1024
    max_xlsx_compression_ratio: float = 100.0


class DatasetLoader:
    """Dispatch supported flat files to deterministic parsers."""

    def __init__(self, limits: DataLoadLimits | None = None) -> None:
        self._limits = limits or DataLoadLimits()

    def load(
        self,
        source: str | Path,
        *,
        encoding: str = "utf-8",
        sheet_name: str | None = None,
    ) -> LoadedTable:
        """Load a supported source into one normalized immutable table."""
        path = Path(source)
        if not path.is_file():
            raise MalformedDataError(
                (
                    DataIssue(
                        code="source_not_found",
                        message=f"Dataset source '{path}' does not exist",
                        affected_fields=("source",),
                    ),
                )
            )
        extension = path.suffix.lower()
        if extension not in {".csv", ".xlsx", ".json", ".parquet", ".pq"}:
            raise UnsupportedFileTypeError(
                (
                    DataIssue(
                        code="unsupported_file_type",
                        message=f"Unsupported dataset format '{extension or '<none>'}'",
                        affected_fields=("source",),
                    ),
                )
            )
        source_stat = path.stat()
        if source_stat.st_size > self._limits.max_file_bytes:
            raise _limit_error(
                "file_size_limit_exceeded",
                f"Dataset exceeds the {self._limits.max_file_bytes}-byte limit",
            )
        checksum = _file_checksum(path)
        modified_at = datetime.fromtimestamp(source_stat.st_mtime, UTC)
        if extension == ".csv":
            table = self._load_csv(path, encoding)
            return LoadedTable(
                name=path.stem,
                source_type="csv",
                format="csv",
                table=table,
                checksum=checksum,
                file_size=source_stat.st_size,
                modified_at=modified_at,
                encoding=encoding,
                sheet_name=None,
                loader="csv",
            )
        if extension == ".json":
            table = self._load_json(path, encoding)
            return LoadedTable(
                name=path.stem,
                source_type="json",
                format="json",
                table=table,
                checksum=checksum,
                file_size=source_stat.st_size,
                modified_at=modified_at,
                encoding=encoding,
                sheet_name=None,
                loader="json",
            )
        if extension in {".parquet", ".pq"}:
            table = self._load_parquet(path)
            return LoadedTable(
                name=path.stem,
                source_type="parquet",
                format="parquet",
                table=table,
                checksum=checksum,
                file_size=source_stat.st_size,
                modified_at=modified_at,
                encoding=None,
                sheet_name=None,
                loader="parquet",
            )
        table, selected_sheet = self._load_excel(path, sheet_name)
        return LoadedTable(
            name=path.stem,
            source_type="excel",
            format="xlsx",
            table=table,
            checksum=checksum,
            file_size=source_stat.st_size,
            modified_at=modified_at,
            encoding=None,
            sheet_name=selected_sheet,
            loader="excel",
        )

    def _load_csv(self, path: Path, encoding: str) -> ImmutableTable:
        _validate_encoding(encoding)
        try:
            selected_encoding = (
                "utf-8-sig" if encoding.casefold() == "utf-8" else encoding
            )
            with path.open("r", encoding=selected_encoding, newline="") as source:
                sample = source.read(65_536)
                source.seek(0)
                try:
                    dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
                except csv.Error:
                    dialect = csv.excel
                reader = csv.reader(source, dialect=dialect, strict=True)
                rows: list[tuple[ScalarValue, ...]] = []
                for row in reader:
                    if not any(value.strip() for value in row):
                        continue
                    if not rows:
                        columns = _validate_columns(tuple(row), self._limits)
                        rows.append(tuple(columns))
                        continue
                    _check_row_budget(len(rows), len(row), self._limits)
                    normalized = tuple(normalize_scalar(value) for value in row)
                    _check_cell_lengths(normalized, self._limits)
                    rows.append(normalized)
        except UnicodeError as error:
            raise _invalid_encoding_error(encoding) from error
        except csv.Error as error:
            raise _malformed_error("malformed_csv", str(error)) from error
        if not rows:
            raise _empty_error()
        columns = tuple(str(value) for value in rows[0])
        return _build_table(columns, tuple(rows[1:]))

    def _load_json(self, path: Path, encoding: str) -> ImmutableTable:
        _validate_encoding(encoding)
        try:
            with path.open("r", encoding=encoding) as source:
                payload = json.load(source, object_pairs_hook=_unique_object)
        except UnicodeError as error:
            raise _invalid_encoding_error(encoding) from error
        except DuplicateColumnsError:
            raise
        except (json.JSONDecodeError, ValueError) as error:
            raise _malformed_error("malformed_json", str(error)) from error
        _validate_json_structure(payload)
        records = _json_records(payload)
        if not records:
            raise _empty_error()
        if any(
            isinstance(value, (dict, list))
            for record in records
            for value in record.values()
        ):
            raise _malformed_error(
                "nested_json_not_supported",
                "Nested JSON values require an explicit flattening policy",
            )
        ordered_columns: list[str] = []
        for record in records:
            for key in record:
                if key not in ordered_columns:
                    ordered_columns.append(key)
        columns = _validate_columns(tuple(ordered_columns), self._limits)
        if len(records) > self._limits.max_rows:
            raise _limit_error(
                "row_limit_exceeded",
                f"Dataset exceeds the {self._limits.max_rows}-row limit",
            )
        rows = tuple(
            tuple(normalize_scalar(record.get(column)) for column in columns)
            for record in records
        )
        for row in rows:
            _check_cell_lengths(row, self._limits)
        _check_row_budget(len(rows), len(columns), self._limits)
        return _build_table(columns, rows)

    def _load_excel(
        self,
        path: Path,
        requested_sheet: str | None,
    ) -> tuple[ImmutableTable, str]:
        _preflight_xlsx(path, self._limits)
        workbook: Any | None = None
        try:
            from openpyxl import load_workbook  # type: ignore[import-untyped]

            workbook = load_workbook(path, read_only=True, data_only=True)
            selected_sheet = requested_sheet or str(workbook.active.title)
            if selected_sheet not in workbook.sheetnames:
                raise _corrupted_excel_error(
                    f"Worksheet '{selected_sheet}' does not exist"
                )
            worksheet = workbook[selected_sheet]
            source_rows: list[tuple[object, ...]] = []
            for raw_row in worksheet.iter_rows(values_only=True):
                row = tuple(raw_row)
                if not any(value is not None and str(value).strip() for value in row):
                    continue
                source_rows.append(row)
                if len(source_rows) > self._limits.max_rows + 25:
                    raise _limit_error(
                        "row_limit_exceeded",
                        f"Dataset exceeds the {self._limits.max_rows}-row limit",
                    )
        except DataIntelligenceError:
            raise
        except Exception as error:
            raise _corrupted_excel_error(str(error)) from error
        finally:
            if workbook is not None:
                workbook.close()
        if not source_rows:
            raise _empty_error()
        header_index = _header_row_index(source_rows)
        header = _trim_trailing_empty(source_rows[header_index])
        columns = _validate_columns(header, self._limits)
        rows = tuple(
            tuple(
                normalize_scalar(value) for value in _trim_to_width(row, len(columns))
            )
            for row in source_rows[header_index + 1 :]
            if any(value is not None and str(value).strip() for value in row)
        )
        for row in rows:
            _check_cell_lengths(row, self._limits)
        _check_row_budget(len(rows), len(columns), self._limits)
        return _build_table(columns, rows), selected_sheet

    def _load_parquet(self, path: Path) -> ImmutableTable:
        try:
            import pyarrow.parquet as parquet  # type: ignore[import-untyped]
        except ImportError as error:
            raise _malformed_error(
                "parquet_dependency_missing",
                "PyArrow is required to load Parquet datasets",
            ) from error
        try:
            parquet_file: Any = parquet.ParquetFile(path)
            columns = _validate_columns(
                tuple(parquet_file.schema_arrow.names),
                self._limits,
            )
            if parquet_file.metadata.num_rows > self._limits.max_rows:
                raise _limit_error(
                    "row_limit_exceeded",
                    f"Dataset exceeds the {self._limits.max_rows}-row limit",
                )
            rows: list[tuple[ScalarValue, ...]] = []
            for batch in parquet_file.iter_batches(batch_size=10_000):
                for record in batch.to_pylist():
                    if any(
                        isinstance(value, (dict, list)) for value in record.values()
                    ):
                        raise _malformed_error(
                            "nested_parquet_not_supported",
                            (
                                "Nested Parquet fields require an explicit "
                                "flattening policy"
                            ),
                        )
                    row = tuple(
                        normalize_scalar(record.get(column)) for column in columns
                    )
                    _check_cell_lengths(row, self._limits)
                    rows.append(row)
            _check_row_budget(len(rows), len(columns), self._limits)
            return _build_table(columns, tuple(rows))
        except DataIntelligenceError:
            raise
        except Exception as error:
            raise _malformed_error(
                "malformed_parquet",
                "Parquet dataset could not be read",
            ) from error


def _validate_encoding(encoding: str) -> None:
    try:
        codecs.lookup(encoding)
    except LookupError as error:
        raise _invalid_encoding_error(encoding) from error


def _validate_columns(
    values: tuple[object, ...],
    limits: DataLoadLimits,
) -> tuple[str, ...]:
    if not values:
        raise _empty_error()
    if any(not isinstance(value, str) or not value.strip() for value in values):
        raise _malformed_error(
            "invalid_column_name",
            "Every source column must have a non-empty string name",
        )
    if len(values) > limits.max_columns:
        raise _limit_error(
            "column_limit_exceeded",
            f"Dataset exceeds the {limits.max_columns}-column limit",
        )
    columns = tuple(_normalize_header(str(value)) for value in values)
    normalized_keys = tuple(column.casefold() for column in columns)
    duplicates = tuple(
        sorted(
            {
                columns[index]
                for index, key in enumerate(normalized_keys)
                if normalized_keys.count(key) > 1
            }
        )
    )
    if duplicates:
        raise DuplicateColumnsError(
            (
                DataIssue(
                    code="duplicate_columns",
                    message=f"Duplicate columns detected: {', '.join(duplicates)}",
                    affected_fields=duplicates,
                ),
            )
        )
    return columns


def _normalize_header(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).strip().split())


def _file_checksum(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _check_row_budget(
    row_count: int,
    column_count: int,
    limits: DataLoadLimits,
) -> None:
    if row_count > limits.max_rows:
        raise _limit_error(
            "row_limit_exceeded",
            f"Dataset exceeds the {limits.max_rows}-row limit",
        )
    if column_count > limits.max_columns:
        raise _limit_error(
            "column_limit_exceeded",
            f"Dataset exceeds the {limits.max_columns}-column limit",
        )
    if row_count * column_count > limits.max_cells:
        raise _limit_error(
            "cell_limit_exceeded",
            f"Dataset exceeds the {limits.max_cells}-cell limit",
        )


def _check_cell_lengths(
    row: tuple[ScalarValue, ...],
    limits: DataLoadLimits,
) -> None:
    if any(
        isinstance(value, str) and len(value) > limits.max_cell_characters
        for value in row
    ):
        raise _limit_error(
            "cell_length_limit_exceeded",
            "Dataset contains a cell that exceeds the configured character limit",
        )


def _preflight_xlsx(path: Path, limits: DataLoadLimits) -> None:
    try:
        with zipfile.ZipFile(path) as archive:
            entries = archive.infolist()
            if len(entries) > limits.max_xlsx_entries:
                raise _limit_error(
                    "xlsx_entry_limit_exceeded",
                    "Excel archive contains too many entries",
                )
            names = {entry.filename.casefold() for entry in entries}
            if "[content_types].xml" not in names or "xl/workbook.xml" not in names:
                raise _corrupted_excel_error("File is not a valid XLSX workbook")
            if any(name.endswith("vbaproject.bin") for name in names):
                raise _corrupted_excel_error("Macro-enabled workbooks are not allowed")
            expanded = sum(entry.file_size for entry in entries)
            compressed = sum(max(entry.compress_size, 1) for entry in entries)
            if expanded > limits.max_xlsx_expanded_bytes:
                raise _limit_error(
                    "xlsx_expanded_size_limit_exceeded",
                    "Excel archive expands beyond the configured limit",
                )
            if expanded / max(compressed, 1) > limits.max_xlsx_compression_ratio:
                raise _limit_error(
                    "xlsx_compression_ratio_exceeded",
                    "Excel archive has an unsafe compression ratio",
                )
    except DataIntelligenceError:
        raise
    except (OSError, zipfile.BadZipFile) as error:
        raise _corrupted_excel_error("File is not a valid XLSX archive") from error


def _header_row_index(rows: list[tuple[object, ...]]) -> int:
    candidates: list[tuple[int, int]] = []
    for index, row in enumerate(rows[:25]):
        trimmed = _trim_trailing_empty(row)
        if trimmed and all(
            isinstance(value, str) and value.strip() for value in trimmed
        ):
            candidates.append((len(trimmed), index))
    if not candidates:
        raise _malformed_error(
            "header_row_not_found",
            "Excel sheet does not contain a usable header row in its first 25 rows",
        )
    return max(candidates, key=lambda item: (item[0], -item[1]))[1]


def _trim_trailing_empty(row: tuple[object, ...]) -> tuple[object, ...]:
    end = len(row)
    while end and (row[end - 1] is None or not str(row[end - 1]).strip()):
        end -= 1
    return row[:end]


def _trim_to_width(row: tuple[object, ...], width: int) -> tuple[object, ...]:
    trimmed = _trim_trailing_empty(row)
    if len(trimmed) > width:
        return trimmed
    return trimmed + (None,) * (width - len(trimmed))


def _build_table(
    columns: tuple[str, ...],
    rows: tuple[tuple[ScalarValue, ...], ...],
) -> ImmutableTable:
    if not rows or all(all(_is_missing(value) for value in row) for row in rows):
        raise _empty_error()
    invalid_widths = tuple(
        str(index + 2) for index, row in enumerate(rows) if len(row) != len(columns)
    )
    if invalid_widths:
        raise _malformed_error(
            "inconsistent_row_width",
            f"Rows have a different column count: {', '.join(invalid_widths)}",
        )
    return ImmutableTable(columns=columns, rows=rows)


def _json_records(payload: object) -> tuple[dict[str, object], ...]:
    if isinstance(payload, list) and all(isinstance(item, dict) for item in payload):
        return tuple(payload)
    if (
        isinstance(payload, dict)
        and payload
        and all(isinstance(value, list) for value in payload.values())
    ):
        lengths = {len(value) for value in payload.values()}
        if len(lengths) != 1:
            raise ValueError("JSON column arrays must have equal lengths")
        row_count = next(iter(lengths))
        return tuple(
            {key: values[index] for key, values in payload.items()}
            for index in range(row_count)
        )
    raise ValueError("JSON must be an array of objects or an object of arrays")


def _validate_json_structure(value: object, *, depth: int = 0) -> None:
    if depth > 20:
        raise _malformed_error(
            "json_depth_limit_exceeded",
            "JSON nesting exceeds the supported depth",
        )
    if isinstance(value, dict):
        for item in value.values():
            _validate_json_structure(item, depth=depth + 1)
    elif isinstance(value, list):
        for item in value:
            _validate_json_structure(item, depth=depth + 1)
    elif not isinstance(value, (str, int, float, bool, type(None))):
        raise _malformed_error(
            "unsupported_json_value", "JSON contains unsupported data"
        )


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    keys = tuple(key for key, _ in pairs)
    duplicates = tuple(sorted({key for key in keys if keys.count(key) > 1}))
    if duplicates:
        raise DuplicateColumnsError(
            (
                DataIssue(
                    code="duplicate_columns",
                    message=f"Duplicate JSON keys detected: {', '.join(duplicates)}",
                    affected_fields=duplicates,
                ),
            )
        )
    return dict(pairs)


def _is_missing(value: ScalarValue) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _invalid_encoding_error(encoding: str) -> InvalidEncodingError:
    return InvalidEncodingError(
        (
            DataIssue(
                code="invalid_encoding",
                message=f"Source cannot be decoded using '{encoding}'",
                affected_fields=("encoding",),
            ),
        )
    )


def _empty_error() -> EmptyDatasetError:
    return EmptyDatasetError(
        (
            DataIssue(
                code="empty_dataset",
                message="Dataset must contain columns and at least one data row",
                affected_fields=("source",),
            ),
        )
    )


def _malformed_error(code: str, detail: str) -> MalformedDataError:
    return MalformedDataError(
        (
            DataIssue(
                code=code,
                message=detail,
                affected_fields=("source",),
            ),
        )
    )


def _limit_error(code: str, detail: str) -> MalformedDataError:
    return MalformedDataError(
        (
            DataIssue(
                code=code,
                message=detail,
                affected_fields=("source",),
            ),
        )
    )


def _corrupted_excel_error(detail: str) -> CorruptedExcelError:
    return CorruptedExcelError(
        (
            DataIssue(
                code="corrupted_excel",
                message=detail or "Excel workbook could not be read",
                affected_fields=("source", "sheet_name"),
            ),
        )
    )
