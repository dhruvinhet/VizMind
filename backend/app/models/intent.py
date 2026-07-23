"""Structured semantic representation of a visualization request."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue, StringConstraints

NonEmptyString = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class FilterIntent(BaseModel):
    """A filter condition extracted from the user's request."""

    model_config = ConfigDict(extra="forbid")

    field: NonEmptyString
    operator: Literal[
        "eq",
        "ne",
        "gt",
        "gte",
        "lt",
        "lte",
        "in",
        "not_in",
        "contains",
        "between",
    ]
    value: JsonValue


class AggregationIntent(BaseModel):
    """An aggregation requested for a measure."""

    model_config = ConfigDict(extra="forbid")

    measure: NonEmptyString
    function: Literal[
        "sum",
        "average",
        "count",
        "minimum",
        "maximum",
        "median",
        "distinct_count",
    ]
    alias: NonEmptyString | None = None


class SortIntent(BaseModel):
    """A requested ordering for an output field."""

    model_config = ConfigDict(extra="forbid")

    field: NonEmptyString
    direction: Literal["ascending", "descending"] = "ascending"


class IntentTensor(BaseModel):
    """Validated semantic intent consumed by later VizMind modules."""

    model_config = ConfigDict(extra="forbid")

    original_query: NonEmptyString
    task: NonEmptyString
    measures: list[NonEmptyString] = Field(default_factory=list)
    dimensions: list[NonEmptyString] = Field(default_factory=list)
    filters: list[FilterIntent] = Field(default_factory=list)
    aggregations: list[AggregationIntent] = Field(default_factory=list)
    sorting: list[SortIntent] = Field(default_factory=list)
    chart_preferences: list[NonEmptyString] = Field(default_factory=list)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    ambiguity_detected: bool = False
    reasoning: str | None = None
    metadata: dict[str, JsonValue] = Field(default_factory=dict)
