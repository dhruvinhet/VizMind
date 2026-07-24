"""Strongly typed renderer-neutral specifications and adapter output."""

from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue, StringConstraints

from app.visualizations.models import RendererConfiguration

NonEmptyString = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class RenderableChartType(StrEnum):
    """Chart families understood by the renderer layer."""

    BAR = "bar"
    HORIZONTAL_BAR = "horizontal_bar"
    LINE = "line"
    HISTOGRAM = "histogram"
    SCATTER = "scatter"
    STACKED_BAR = "stacked_bar"
    PIE = "pie"
    TABLE = "table"


class RenderableEncodingRole(StrEnum):
    """Renderer-neutral semantic role of an encoded field."""

    MEASURE = "measure"
    DIMENSION = "dimension"


class RenderChannel(StrEnum):
    """Renderer-neutral visual encoding channels."""

    X = "x"
    Y = "y"
    COLOR = "color"
    SIZE = "size"
    FACET = "facet"


class RenderableEncoding(BaseModel):
    """Renderer-neutral field assignment for one visual channel."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    field: NonEmptyString
    role: RenderableEncodingRole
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


class RenderAggregation(BaseModel):
    """Renderer-neutral aggregation copied from a VisualizationPlan."""

    model_config = ConfigDict(extra="forbid", frozen=True)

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


class RenderFilter(BaseModel):
    """Renderer-neutral filter copied from a VisualizationPlan."""

    model_config = ConfigDict(extra="forbid", frozen=True)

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


class RenderSort(BaseModel):
    """Renderer-neutral sorting copied from a VisualizationPlan."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    field: NonEmptyString
    direction: Literal["ascending", "descending"]


class RendererMetadata(BaseModel):
    """Deterministic provenance for a mapped renderable visualization."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    mapping_version: Literal["1.0"] = "1.0"
    source_state_id: NonEmptyString
    source_confidence: float = Field(ge=0.0, le=1.0)
    plan_warnings: list[str] = Field(default_factory=list)


class RenderableVisualization(BaseModel):
    """Complete renderer-neutral visualization specification."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    chart_type: RenderableChartType
    visualization_id: NonEmptyString | None = None
    renderer_configuration: RendererConfiguration | None = None
    encodings: dict[RenderChannel, RenderableEncoding]
    available_encodings: tuple[RenderableEncoding, ...] = ()
    aggregations: list[RenderAggregation] = Field(default_factory=list)
    filters: list[RenderFilter] = Field(default_factory=list)
    sorting: list[RenderSort] = Field(default_factory=list)
    title: str | None = None
    description: str | None = None
    renderer_metadata: RendererMetadata


class RendererOutput(BaseModel):
    """Typed renderer adapter output containing a deterministic specification."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    renderer: NonEmptyString
    media_type: NonEmptyString
    specification: dict[str, JsonValue]
    alternatives: list["AlternativeRendererOutput"] = Field(default_factory=list)


class AlternativeRendererOutput(BaseModel):
    """Pre-rendered valid alternative for instant client-side switching."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    visualization_id: NonEmptyString
    display_name: NonEmptyString
    confidence: float = Field(ge=0.0, le=1.0)
    reason: NonEmptyString
    specification: dict[str, JsonValue]
