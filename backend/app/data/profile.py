"""Immutable dataset profile and deterministic quality scoring models."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.data.statistics import (
    BooleanStatistics,
    CategoricalStatistics,
    NumericStatistics,
    TemporalStatistics,
)
from app.data.types import json_scalar

if TYPE_CHECKING:
    from app.data.dataset import ImmutableTable
    from app.data.inference import InferenceResult

NonEmptyString = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class MissingValueSummary(BaseModel):
    """Missing-value count and ratio for one column."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    column: NonEmptyString
    count: int = Field(ge=0)
    ratio: float = Field(ge=0.0, le=1.0)


class NamedNumericStatistics(BaseModel):
    """Numeric statistics paired with a column name."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    column: NonEmptyString
    statistics: NumericStatistics


class NamedCategoricalStatistics(BaseModel):
    """Categorical statistics paired with a column name."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    column: NonEmptyString
    statistics: CategoricalStatistics


class NamedBooleanStatistics(BaseModel):
    """Boolean statistics paired with a column name."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    column: NonEmptyString
    statistics: BooleanStatistics


class NamedTemporalStatistics(BaseModel):
    """Temporal statistics paired with a column name."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    column: NonEmptyString
    statistics: TemporalStatistics


class QualityComponents(BaseModel):
    """Auditable normalized inputs to the quality score."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    completeness: float = Field(ge=0.0, le=1.0)
    row_uniqueness: float = Field(ge=0.0, le=1.0)
    column_consistency: float = Field(ge=0.0, le=1.0)
    identifier_uniqueness: float = Field(ge=0.0, le=1.0)


class Profile(BaseModel):
    """Canonical immutable profile for the complete dataset."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    row_count: int = Field(ge=1)
    column_count: int = Field(ge=1)
    missing_value_summary: tuple[MissingValueSummary, ...]
    duplicate_row_count: int = Field(ge=0)
    memory_usage_bytes: int = Field(ge=0)
    numeric_statistics: tuple[NamedNumericStatistics, ...] = Field(
        default_factory=tuple
    )
    categorical_statistics: tuple[NamedCategoricalStatistics, ...] = Field(
        default_factory=tuple
    )
    boolean_statistics: tuple[NamedBooleanStatistics, ...] = Field(
        default_factory=tuple
    )
    temporal_statistics: tuple[NamedTemporalStatistics, ...] = Field(
        default_factory=tuple
    )
    quality_score: float = Field(ge=0.0, le=100.0)
    quality_components: QualityComponents


class ProfileBuilder:
    """Build deterministic dataset profiles from immutable schema output."""

    def build(
        self,
        table: ImmutableTable,
        inference: InferenceResult,
    ) -> Profile:
        """Create aggregate statistics and a weighted quality score."""
        schema = inference.schema
        missing_items: list[MissingValueSummary] = []
        for name in table.columns:
            values = table.column_values(name)
            count = sum(_is_missing(value) for value in values)
            missing_items.append(
                MissingValueSummary(
                    column=name,
                    count=count,
                    ratio=count / table.row_count,
                )
            )
        missing = tuple(missing_items)
        duplicate_count = table.row_count - len(set(table.rows))
        total_cells = table.row_count * table.column_count
        missing_cells = sum(summary.count for summary in missing)
        completeness = 1.0 - (missing_cells / total_cells)
        row_uniqueness = 1.0 - (duplicate_count / table.row_count)
        column_consistency = sum(item.ratio for item in inference.consistency) / len(
            inference.consistency
        )
        identifier_columns = tuple(
            column
            for column in schema.columns
            if column.name in schema.identifier_columns
        )
        identifier_uniqueness = (
            sum(column.cardinality / table.row_count for column in identifier_columns)
            / len(identifier_columns)
            if identifier_columns
            else 1.0
        )
        components = QualityComponents(
            completeness=round(completeness, 6),
            row_uniqueness=round(row_uniqueness, 6),
            column_consistency=round(column_consistency, 6),
            identifier_uniqueness=round(identifier_uniqueness, 6),
        )
        score = round(
            100
            * (
                0.4 * completeness
                + 0.25 * row_uniqueness
                + 0.2 * column_consistency
                + 0.15 * identifier_uniqueness
            ),
            2,
        )
        canonical_rows = tuple(
            tuple(json_scalar(value) for value in row) for row in table.rows
        )
        memory_usage = len(
            json.dumps(
                {"columns": table.columns, "rows": canonical_rows},
                ensure_ascii=False,
                separators=(",", ":"),
            ).encode("utf-8")
        )
        return Profile(
            row_count=table.row_count,
            column_count=table.column_count,
            missing_value_summary=missing,
            duplicate_row_count=duplicate_count,
            memory_usage_bytes=memory_usage,
            numeric_statistics=tuple(
                NamedNumericStatistics(
                    column=column.name,
                    statistics=column.statistics.numeric,
                )
                for column in schema.columns
                if column.statistics.numeric is not None
            ),
            categorical_statistics=tuple(
                NamedCategoricalStatistics(
                    column=column.name,
                    statistics=column.statistics.categorical,
                )
                for column in schema.columns
                if column.statistics.categorical is not None
            ),
            boolean_statistics=tuple(
                NamedBooleanStatistics(
                    column=column.name,
                    statistics=column.statistics.boolean,
                )
                for column in schema.columns
                if column.statistics.boolean is not None
            ),
            temporal_statistics=tuple(
                NamedTemporalStatistics(
                    column=column.name,
                    statistics=column.statistics.temporal,
                )
                for column in schema.columns
                if column.statistics.temporal is not None
            ),
            quality_score=score,
            quality_components=components,
        )


def _is_missing(value: object) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())
