"""Renderer-independent visualization plan models."""

from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.models.intent import AggregationIntent, FilterIntent, SortIntent
from app.visualizations.models import (
    RendererConfiguration,
    VisualizationRecommendation,
)

NonEmptyString = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class ChartType(StrEnum):
    """Symbolic chart families supported by the planner."""

    BAR = "bar"
    HORIZONTAL_BAR = "horizontal_bar"
    LINE = "line"
    HISTOGRAM = "histogram"
    SCATTER = "scatter"
    STACKED_BAR = "stacked_bar"
    PIE = "pie"
    TABLE = "table"


class EncodingRole(StrEnum):
    """Semantic role of a field assigned to an encoding channel."""

    MEASURE = "measure"
    DIMENSION = "dimension"


class EncodingSpec(BaseModel):
    """Renderer-independent assignment of a data field to a channel."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    field: NonEmptyString
    role: EncodingRole
    aggregation: (
        Literal[
            "sum",
            "average",
            "count",
            "minimum",
            "maximum",
            "median",
            "distinct_count",
        ]
        | None
    ) = None


class PlannerMetadata(BaseModel):
    """Deterministic search metadata associated with a selected plan."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    selected_state_id: NonEmptyString
    heuristic_score: float
    explored_states: int = Field(ge=1)
    beam_width: int = Field(ge=1)
    search_depth: int = Field(ge=0)


class VisualizationPlan(BaseModel):
    """Validated symbolic plan consumed by later renderer-independent stages."""

    model_config = ConfigDict(extra="forbid")

    task: NonEmptyString
    recommended_chart: ChartType
    visualization_id: NonEmptyString | None = None
    renderer_configuration: RendererConfiguration | None = None
    x_encoding: EncodingSpec | None = None
    y_encoding: EncodingSpec | None = None
    color_encoding: EncodingSpec | None = None
    size_encoding: EncodingSpec | None = None
    facet_encoding: EncodingSpec | None = None
    aggregation_plan: list[AggregationIntent] = Field(default_factory=list)
    sorting: list[SortIntent] = Field(default_factory=list)
    filters: list[FilterIntent] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)
    planner_metadata: PlannerMetadata
    recommendations: list[VisualizationRecommendation] = Field(default_factory=list)
    available_encodings: list[EncodingSpec] = Field(default_factory=list)
