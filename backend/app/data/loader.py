"""Deterministic CSV, Excel, and JSON loaders."""

import codecs
import csv
import hashlib
import json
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
    source_type: Literal["csv", "excel", "json"]
    format: Literal["csv", "xlsx", "json"]
    table: ImmutableTable
    checksum: str
    file_size: int
    modified_at: datetime
    encoding: str | None
    sheet_name: str | None
    loader: Literal["csv", "excel", "json"]


class DatasetLoader:
    """Dispatch supported flat files to deterministic parsers."""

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
        if extension not in {".csv", ".xlsx", ".json"}:
            raise UnsupportedFileTypeError(
                (
                    DataIssue(
                        code="unsupported_file_type",
                        message=f"Unsupported dataset format '{extension or '<none>'}'",
                        affected_fields=("source",),
                    ),
                )
            )
        content = path.read_bytes()
        checksum = hashlib.sha256(content).hexdigest()
        modified_at = datetime.fromtimestamp(path.stat().st_mtime, UTC)
        if extension == ".csv":
            table = self._load_csv(path, encoding)
            return LoadedTable(
                name=path.stem,
                source_type="csv",
                format="csv",
                table=table,
                checksum=checksum,
                file_size=len(content),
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
                file_size=len(content),
                modified_at=modified_at,
                encoding=encoding,
                sheet_name=None,
                loader="json",
            )
        table, selected_sheet = self._load_excel(path, sheet_name)
        return LoadedTable(
            name=path.stem,
            source_type="excel",
            format="xlsx",
            table=table,
            checksum=checksum,
            file_size=len(content),
            modified_at=modified_at,
            encoding=None,
            sheet_name=selected_sheet,
            loader="excel",
        )

    def _load_csv(self, path: Path, encoding: str) -> ImmutableTable:
        _validate_encoding(encoding)
        try:
            with path.open("r", encoding=encoding, newline="") as source:
                rows = tuple(csv.reader(source, strict=True))
        except UnicodeError as error:
            raise _invalid_encoding_error(encoding) from error
        except csv.Error as error:
            raise _malformed_error("malformed_csv", str(error)) from error
        if not rows:
            raise _empty_error()
        columns = _validate_columns(tuple(rows[0]))
        data_rows = tuple(
            tuple(normalize_scalar(value) for value in row) for row in rows[1:]
        )
        return _build_table(columns, data_rows)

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
        records = _json_records(payload)
        if not records:
            raise _empty_error()
        ordered_columns: list[str] = []
        for record in records:
            for key in record:
                if key not in ordered_columns:
                    ordered_columns.append(key)
        columns = _validate_columns(tuple(ordered_columns))
        rows = tuple(
            tuple(normalize_scalar(record.get(column)) for column in columns)
            for record in records
        )
        return _build_table(columns, rows)

    def _load_excel(
        self,
        path: Path,
        requested_sheet: str | None,
    ) -> tuple[ImmutableTable, str]:
        try:
            from openpyxl import load_workbook  # type: ignore[import-untyped]

            workbook: Any = load_workbook(path, read_only=True, data_only=True)
            selected_sheet = requested_sheet or str(workbook.active.title)
            if selected_sheet not in workbook.sheetnames:
                workbook.close()
                raise _corrupted_excel_error(
                    f"Worksheet '{selected_sheet}' does not exist"
                )
            worksheet = workbook[selected_sheet]
            source_rows = tuple(worksheet.iter_rows(values_only=True))
            workbook.close()
        except DataIntelligenceError:
            raise
        except Exception as error:
            raise _corrupted_excel_error(str(error)) from error
        if not source_rows:
            raise _empty_error()
        columns = _validate_columns(tuple(source_rows[0]))
        rows = tuple(
            tuple(normalize_scalar(value) for value in row) for row in source_rows[1:]
        )
        return _build_table(columns, rows), selected_sheet


def _validate_encoding(encoding: str) -> None:
    try:
        codecs.lookup(encoding)
    except LookupError as error:
        raise _invalid_encoding_error(encoding) from error


def _validate_columns(values: tuple[object, ...]) -> tuple[str, ...]:
    if not values:
        raise _empty_error()
    if any(not isinstance(value, str) or not value.strip() for value in values):
        raise _malformed_error(
            "invalid_column_name",
            "Every source column must have a non-empty string name",
        )
    columns = tuple(str(value) for value in values)
    duplicates = tuple(
        sorted({column for column in columns if columns.count(column) > 1})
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
