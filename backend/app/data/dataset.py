"""Canonical immutable dataset and raw table models."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.data.metadata import DatasetMetadata
from app.data.profile import Profile
from app.data.relationships import RelationshipGraph
from app.data.schema import Column, Schema
from app.data.types import ScalarValue

NonEmptyString = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class ImmutableTable(BaseModel):
    """Tuple-backed canonical tabular payload preserved from the source."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        populate_by_name=True,
    )

    columns: tuple[NonEmptyString, ...]
    rows: tuple[tuple[ScalarValue, ...], ...]

    @model_validator(mode="after")
    def validate_shape(self) -> "ImmutableTable":
        """Reject duplicate columns and inconsistent row widths."""
        if len(set(self.columns)) != len(self.columns):
            raise ValueError("ImmutableTable columns must be unique")
        if any(len(row) != len(self.columns) for row in self.rows):
            raise ValueError("ImmutableTable rows must match the column count")
        return self

    @property
    def row_count(self) -> int:
        return len(self.rows)

    @property
    def column_count(self) -> int:
        return len(self.columns)

    def column_values(self, name: str) -> tuple[ScalarValue, ...]:
        """Return one immutable source column by exact name."""
        index = self.columns.index(name)
        return tuple(row[index] for row in self.rows)


class Dataset(BaseModel):
    """Canonical representation consumed by downstream VizMind layers."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        serialize_by_alias=True,
    )

    dataset_id: NonEmptyString
    name: NonEmptyString
    source_type: Literal[
        "csv",
        "excel",
        "json",
        "postgres",
        "mysql",
        "sqlite",
        "sqlserver",
        "rest",
        "parquet",
    ]
    row_count: int = Field(ge=1)
    column_count: int = Field(ge=1)
    columns: tuple[Column, ...]
    dataset_schema: Schema = Field(alias="schema", serialization_alias="schema")
    profile: Profile
    relationships: RelationshipGraph
    metadata: DatasetMetadata
    raw_dataframe: ImmutableTable

    @property
    def schema(self) -> Schema:  # type: ignore[override]
        """Expose the canonical schema under the public Sprint 7 field name."""
        return self.dataset_schema

    @model_validator(mode="after")
    def validate_consistency(self) -> "Dataset":
        """Ensure duplicated summary fields agree with canonical components."""
        if self.row_count != self.raw_dataframe.row_count:
            raise ValueError("Dataset row_count does not match raw_dataframe")
        if self.column_count != self.raw_dataframe.column_count:
            raise ValueError("Dataset column_count does not match raw_dataframe")
        if self.columns != self.dataset_schema.columns:
            raise ValueError("Dataset columns do not match schema columns")
        if (
            self.profile.row_count != self.row_count
            or self.profile.column_count != self.column_count
        ):
            raise ValueError("Dataset profile dimensions do not match dataset")
        return self
