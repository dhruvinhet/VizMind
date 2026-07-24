"""Public models for visualization capabilities and ranked recommendations."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue, StringConstraints

NonEmptyString = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class FieldRequirements(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    required_dimensions: int = Field(default=0, ge=0, le=8)
    required_measures: int = Field(default=0, ge=0, le=8)
    optional_fields: tuple[NonEmptyString, ...] = ()
    supported_data_types: tuple[NonEmptyString, ...] = ()
    supported_aggregations: tuple[NonEmptyString, ...] = ()


class RendererConfiguration(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    renderer: Literal["vega_lite"] = "vega_lite"
    planning_chart: Literal[
        "bar",
        "horizontal_bar",
        "line",
        "histogram",
        "scatter",
        "stacked_bar",
        "pie",
        "table",
    ]
    mark: JsonValue
    options: dict[str, JsonValue] = Field(default_factory=dict)


class VisualizationMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    visualization_id: NonEmptyString
    display_name: NonEmptyString
    description: NonEmptyString
    category: NonEmptyString
    supported_tasks: tuple[NonEmptyString, ...]
    field_requirements: FieldRequirements
    minimum_dataset_size: int = Field(default=1, ge=1)
    maximum_recommended_categories: int | None = Field(default=None, ge=1)
    strengths: tuple[NonEmptyString, ...]
    weaknesses: tuple[NonEmptyString, ...]
    accessibility_summary: NonEmptyString
    renderer_configuration: RendererConfiguration
    capabilities: tuple[NonEmptyString, ...] = ()


class VisualizationValidation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    valid: bool
    issues: tuple[NonEmptyString, ...] = ()


class VisualizationScore(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    visualization_id: NonEmptyString
    score: float = Field(ge=0.0, le=100.0)
    confidence: float = Field(ge=0.0, le=1.0)
    reasons: tuple[NonEmptyString, ...]
    assumptions: tuple[NonEmptyString, ...] = ()
    validation: VisualizationValidation


class VisualizationRecommendation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    visualization_id: NonEmptyString
    display_name: NonEmptyString
    confidence: float = Field(ge=0.0, le=1.0)
    score: float = Field(ge=0.0, le=100.0)
    reason: NonEmptyString
    assumptions: tuple[NonEmptyString, ...] = ()
