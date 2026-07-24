"""Deterministic physical and structural type inference."""

import re
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, time
from math import isfinite

from app.data.dataset import ImmutableTable
from app.data.schema import Column, PhysicalType, Schema, SemanticType
from app.data.statistics import (
    BooleanStatistics,
    ColumnStatistics,
    calculate_categorical,
    calculate_numeric,
    calculate_temporal,
)
from app.data.types import ScalarValue, json_scalar, scalar_key

INTEGER_PATTERN = re.compile(r"^[+-]?\d+$")
UUID_PATTERN = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-5][0-9a-fA-F]{3}-"
    r"[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}$"
)
CURRENCY_PATTERN = re.compile(r"^[\$€£¥₹]\s*")


@dataclass(frozen=True, slots=True)
class ColumnConsistency:
    """Internal auditable consistency result for one column."""

    column: str
    ratio: float


@dataclass(frozen=True, slots=True)
class InferenceResult:
    """Schema plus profile inputs produced by one inference pass."""

    schema: Schema
    consistency: tuple[ColumnConsistency, ...]


class SchemaInferer:
    """Infer schema from values using stable, non-AI rules."""

    def infer(self, table: ImmutableTable) -> InferenceResult:
        """Infer every column and its structural classifications."""
        columns: list[Column] = []
        consistency: list[ColumnConsistency] = []
        index_columns: list[str] = []
        for name in table.columns:
            values = table.column_values(name)
            column, ratio = self._infer_column(name, values, table.row_count)
            columns.append(column)
            consistency.append(ColumnConsistency(column=name, ratio=ratio))
            if _is_sequential_index(values):
                index_columns.append(name)

        column_tuple = tuple(columns)
        candidate_keys = tuple(
            column.name
            for column in column_tuple
            if column.unique and not column.nullable
        )
        primary_keys = tuple(
            column.name
            for column in column_tuple
            if column.name in candidate_keys
            and (
                _normalized_name(column.name) == "id"
                or _normalized_name(column.name).endswith("_id")
            )
        )
        schema = Schema(
            columns=column_tuple,
            primary_keys=primary_keys,
            candidate_keys=candidate_keys,
            index_columns=tuple(index_columns),
            temporal_columns=_columns_of_type(column_tuple, SemanticType.TEMPORAL),
            numeric_columns=_columns_of_type(column_tuple, SemanticType.NUMERIC),
            categorical_columns=_columns_of_type(
                column_tuple, SemanticType.CATEGORICAL
            ),
            boolean_columns=_columns_of_type(column_tuple, SemanticType.BOOLEAN),
            identifier_columns=_columns_of_type(column_tuple, SemanticType.IDENTIFIER),
        )
        return InferenceResult(schema=schema, consistency=tuple(consistency))

    def _infer_column(
        self,
        name: str,
        values: tuple[ScalarValue, ...],
        row_count: int,
    ) -> tuple[Column, float]:
        non_null = tuple(value for value in values if not _is_missing(value))
        physical_types = tuple(_physical_type(value) for value in non_null)
        physical_type = _combine_physical_types(physical_types)
        consistency = _consistency(physical_types)
        cardinality = len({scalar_key(value) for value in non_null})
        unique = len({scalar_key(value) for value in values}) == row_count
        nullable = len(non_null) != row_count
        semantic_type = _semantic_type(
            name,
            physical_type,
            cardinality,
            len(non_null),
            row_count,
            nullable,
            values,
        )
        statistics = _statistics(semantic_type, physical_type, non_null)
        samples: list[object] = []
        seen: set[tuple[str, str]] = set()
        for value in non_null:
            key = scalar_key(value)
            if key not in seen:
                samples.append(json_scalar(value))
                seen.add(key)
            if len(samples) == 5:
                break
        return (
            Column(
                name=name,
                physical_type=physical_type,
                semantic_type=semantic_type,
                nullable=nullable,
                unique=unique,
                cardinality=cardinality,
                statistics=statistics,
                sample_values=tuple(samples),
            ),
            consistency,
        )


def _physical_type(value: ScalarValue) -> PhysicalType:
    if isinstance(value, bool):
        return PhysicalType.BOOLEAN
    if isinstance(value, int):
        return PhysicalType.INTEGER
    if isinstance(value, float):
        return PhysicalType.FLOAT
    if isinstance(value, datetime):
        return PhysicalType.DATETIME
    if isinstance(value, date):
        return PhysicalType.DATE
    if isinstance(value, time):
        return PhysicalType.TIME
    if not isinstance(value, str):
        return PhysicalType.UNKNOWN
    stripped = value.strip()
    lowered = stripped.lower()
    if lowered in {"true", "false", "yes", "no", "y", "n"}:
        return PhysicalType.BOOLEAN
    if INTEGER_PATTERN.fullmatch(stripped):
        return PhysicalType.INTEGER
    try:
        numeric = _parse_number(stripped)
        if isfinite(numeric):
            return PhysicalType.FLOAT
    except ValueError:
        pass
    if "T" in stripped or " " in stripped:
        try:
            datetime.fromisoformat(stripped)
            return PhysicalType.DATETIME
        except ValueError:
            pass
    try:
        _parse_date(stripped)
        return PhysicalType.DATE
    except ValueError:
        pass
    if ":" in stripped:
        try:
            time.fromisoformat(stripped)
            return PhysicalType.TIME
        except ValueError:
            pass
    return PhysicalType.STRING


def _combine_physical_types(types: tuple[PhysicalType, ...]) -> PhysicalType:
    if not types:
        return PhysicalType.UNKNOWN
    distinct = set(types)
    if len(distinct) == 1:
        return types[0]
    if distinct <= {PhysicalType.INTEGER, PhysicalType.FLOAT}:
        return PhysicalType.FLOAT
    return PhysicalType.UNKNOWN


def _consistency(types: tuple[PhysicalType, ...]) -> float:
    if not types:
        return 1.0
    counts = Counter(types)
    numeric_count = counts[PhysicalType.INTEGER] + counts[PhysicalType.FLOAT]
    dominant = max(max(counts.values()), numeric_count)
    return dominant / len(types)


def _semantic_type(
    name: str,
    physical_type: PhysicalType,
    cardinality: int,
    non_null_count: int,
    row_count: int,
    nullable: bool,
    values: tuple[ScalarValue, ...],
) -> SemanticType:
    if physical_type is PhysicalType.BOOLEAN:
        return SemanticType.BOOLEAN
    if physical_type in {
        PhysicalType.DATE,
        PhysicalType.DATETIME,
        PhysicalType.TIME,
    }:
        return SemanticType.TEMPORAL
    if (
        physical_type in {PhysicalType.INTEGER, PhysicalType.STRING}
        and non_null_count > 0
        and _looks_like_identifier(name, values)
    ):
        return SemanticType.IDENTIFIER
    if physical_type in {PhysicalType.INTEGER, PhysicalType.FLOAT}:
        return SemanticType.NUMERIC
    if physical_type is PhysicalType.STRING:
        return SemanticType.CATEGORICAL
    return SemanticType.UNKNOWN


def _statistics(
    semantic_type: SemanticType,
    physical_type: PhysicalType,
    values: tuple[ScalarValue, ...],
) -> ColumnStatistics:
    if semantic_type is SemanticType.NUMERIC:
        return ColumnStatistics(
            numeric=calculate_numeric(tuple(_to_number(value) for value in values))
        )
    if semantic_type is SemanticType.CATEGORICAL:
        return ColumnStatistics(categorical=calculate_categorical(values))
    if semantic_type is SemanticType.BOOLEAN:
        boolean_values = tuple(_to_boolean(value) for value in values)
        return ColumnStatistics(
            boolean=BooleanStatistics(
                true_count=sum(boolean_values),
                false_count=len(boolean_values) - sum(boolean_values),
            )
        )
    if semantic_type is SemanticType.TEMPORAL:
        temporal = tuple(_to_temporal(value, physical_type) for value in values)
        return ColumnStatistics(temporal=calculate_temporal(temporal))
    return ColumnStatistics()


def _to_number(value: ScalarValue) -> float:
    if isinstance(value, bool) or value is None:
        raise ValueError("boolean and null values are not numeric")
    if isinstance(value, (str, int, float)):
        return _parse_number(str(value))
    raise ValueError("temporal values are not numeric")


def _to_boolean(value: ScalarValue) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "yes", "y", "1"}


def _to_temporal(
    value: ScalarValue,
    physical_type: PhysicalType,
) -> date | datetime | time:
    if isinstance(value, (date, datetime, time)):
        return value
    text = str(value).strip()
    if physical_type is PhysicalType.DATETIME:
        return datetime.fromisoformat(text)
    if physical_type is PhysicalType.DATE:
        return _parse_date(text)
    return time.fromisoformat(text)


def _is_missing(value: ScalarValue) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _is_sequential_index(values: tuple[ScalarValue, ...]) -> bool:
    if not values or any(
        _physical_type(value) is not PhysicalType.INTEGER for value in values
    ):
        return False
    integers = tuple(int(str(value)) for value in values)
    return integers == tuple(range(len(values))) or integers == tuple(
        range(1, len(values) + 1)
    )


def _columns_of_type(
    columns: tuple[Column, ...],
    semantic_type: SemanticType,
) -> tuple[str, ...]:
    return tuple(
        column.name for column in columns if column.semantic_type is semantic_type
    )


def _normalized_name(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.strip().lower()).strip("_")


def _looks_like_identifier(
    name: str,
    values: tuple[ScalarValue, ...],
) -> bool:
    normalized = _normalized_name(name)
    return (
        normalized == "id"
        or normalized.endswith("_id")
        or normalized == "key"
        or normalized.endswith("_key")
        or normalized.endswith(("_code", "_number", "_sku", "_uuid"))
        or all(
            isinstance(value, str) and UUID_PATTERN.fullmatch(value.strip())
            for value in values
            if value is not None and str(value).strip()
        )
        or _is_sequential_index(values)
    )


def _parse_number(value: str) -> float:
    normalized = value.strip().replace("\u00a0", "")
    negative = normalized.startswith("(") and normalized.endswith(")")
    if negative:
        normalized = normalized[1:-1].strip()
    percent = normalized.endswith("%")
    if percent:
        normalized = normalized[:-1].strip()
    normalized = CURRENCY_PATTERN.sub("", normalized).replace(",", "")
    number = float(normalized)
    if not isfinite(number):
        raise ValueError("numeric value must be finite")
    if negative:
        number = -number
    return number / 100 if percent else number


def _parse_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError:
        pass
    formats = (
        "%Y/%m/%d",
        "%d-%b-%Y",
        "%d %b %Y",
        "%b %d, %Y",
        "%B %d, %Y",
    )
    for format_string in formats:
        try:
            return datetime.strptime(value, format_string).date()
        except ValueError:
            continue
    numeric = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", value)
    if numeric is not None:
        first, second, year = (int(item) for item in numeric.groups())
        if first > 12 >= second:
            return date(year, second, first)
        if second > 12 >= first:
            return date(year, first, second)
        raise ValueError("ambiguous numeric date")
    raise ValueError("unsupported date format")
