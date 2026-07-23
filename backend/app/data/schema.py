"""Canonical column and dataset schema models."""

from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, JsonValue, StringConstraints

from app.data.statistics import ColumnStatistics

NonEmptyString = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class PhysicalType(StrEnum):
    """Observed physical representation of a column."""

    INTEGER = "integer"
    FLOAT = "float"
    BOOLEAN = "boolean"
    STRING = "string"
    DATE = "date"
    DATETIME = "datetime"
    TIME = "time"
    UNKNOWN = "unknown"


class SemanticType(StrEnum):
    """Structural, non-business role inferred from column values."""

    IDENTIFIER = "identifier"
    CATEGORICAL = "categorical"
    NUMERIC = "numeric"
    TEMPORAL = "temporal"
    BOOLEAN = "boolean"
    UNKNOWN = "unknown"


class Column(BaseModel):
    """Strongly typed immutable description of one source column."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: NonEmptyString
    physical_type: PhysicalType
    semantic_type: SemanticType
    nullable: bool
    unique: bool
    cardinality: int = Field(ge=0)
    statistics: ColumnStatistics
    sample_values: tuple[JsonValue, ...] = Field(default_factory=tuple)


class Schema(BaseModel):
    """Canonical immutable dataset schema and structural classifications."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    columns: tuple[Column, ...]
    primary_keys: tuple[NonEmptyString, ...] = Field(default_factory=tuple)
    candidate_keys: tuple[NonEmptyString, ...] = Field(default_factory=tuple)
    index_columns: tuple[NonEmptyString, ...] = Field(default_factory=tuple)
    temporal_columns: tuple[NonEmptyString, ...] = Field(default_factory=tuple)
    numeric_columns: tuple[NonEmptyString, ...] = Field(default_factory=tuple)
    categorical_columns: tuple[NonEmptyString, ...] = Field(default_factory=tuple)
    boolean_columns: tuple[NonEmptyString, ...] = Field(default_factory=tuple)
    identifier_columns: tuple[NonEmptyString, ...] = Field(default_factory=tuple)
