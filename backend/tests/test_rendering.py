"""Renderer-neutral mapping, registry, and Vega-Lite adapter tests."""

import json
from typing import Any, cast

import pytest
from pydantic import ValidationError

from app.models.intent import AggregationIntent, FilterIntent, SortIntent
from app.planning.plan import (
    ChartType,
    EncodingRole,
    EncodingSpec,
    PlannerMetadata,
    VisualizationPlan,
)
from app.rendering.adapter import RendererName, VegaLiteAdapter
from app.rendering.exceptions import (
    RendererRegistryError,
    RendererValidationError,
    UnsupportedChartError,
)
from app.rendering.mapper import VisualizationPlanMapper
from app.rendering.registry import RendererRegistry, build_renderer_registry
from app.rendering.renderer import RenderingEngine
from app.rendering.specification import (
    RenderableChartType,
    RenderableEncoding,
    RenderableEncodingRole,
    RenderableVisualization,
    RenderAggregation,
    RenderChannel,
    RendererMetadata,
)


def _planner_metadata() -> PlannerMetadata:
    return PlannerMetadata(
        selected_state_id="state-render-1",
        heuristic_score=4.2,
        explored_states=12,
        beam_width=3,
        search_depth=7,
    )


def _plan(chart: ChartType) -> VisualizationPlan:
    dimension = EncodingSpec(field="region", role=EncodingRole.DIMENSION)
    group = EncodingSpec(field="segment", role=EncodingRole.DIMENSION)
    measure = EncodingSpec(field="sales", role=EncodingRole.MEASURE)
    aggregated = EncodingSpec(
        field="sales",
        role=EncodingRole.MEASURE,
        aggregation="sum",
    )
    common = {
        "task": "comparison",
        "recommended_chart": chart,
        "confidence": 0.91,
        "planner_metadata": _planner_metadata(),
    }
    if chart is ChartType.BAR:
        return VisualizationPlan(
            **common,
            x_encoding=dimension,
            y_encoding=aggregated,
            aggregation_plan=[AggregationIntent(measure="sales", function="sum")],
        )
    if chart is ChartType.HORIZONTAL_BAR:
        return VisualizationPlan(
            **common,
            x_encoding=aggregated,
            y_encoding=dimension,
            aggregation_plan=[AggregationIntent(measure="sales", function="sum")],
        )
    if chart is ChartType.LINE:
        return VisualizationPlan(
            **common,
            x_encoding=EncodingSpec(field="month", role=EncodingRole.DIMENSION),
            y_encoding=aggregated,
            aggregation_plan=[AggregationIntent(measure="sales", function="sum")],
        )
    if chart is ChartType.SCATTER:
        return VisualizationPlan(
            **common,
            x_encoding=measure,
            y_encoding=EncodingSpec(field="profit", role=EncodingRole.MEASURE),
        )
    if chart is ChartType.HISTOGRAM:
        return VisualizationPlan(**common, x_encoding=measure)
    if chart is ChartType.PIE:
        return VisualizationPlan(
            **common,
            x_encoding=dimension,
            y_encoding=aggregated,
            aggregation_plan=[AggregationIntent(measure="sales", function="sum")],
        )
    if chart is ChartType.STACKED_BAR:
        return VisualizationPlan(
            **common,
            x_encoding=dimension,
            y_encoding=aggregated,
            color_encoding=group,
            aggregation_plan=[AggregationIntent(measure="sales", function="sum")],
        )
    return VisualizationPlan(**common, x_encoding=dimension)


def _renderable(chart: ChartType) -> RenderableVisualization:
    return VisualizationPlanMapper().map(_plan(chart))


def test_renderable_visualization_is_strongly_validated() -> None:
    """The neutral model rejects invalid metadata and unknown fields."""
    with pytest.raises(ValidationError):
        RenderableVisualization(
            chart_type=RenderableChartType.BAR,
            encodings={},
            renderer_metadata=RendererMetadata(
                source_state_id="state",
                source_confidence=1.1,
            ),
            vega_lite={},  # type: ignore[call-arg]
        )


def test_mapper_preserves_plan_fields_without_mutation() -> None:
    """Mapping copies every renderer-relevant field into neutral types."""
    plan = _plan(ChartType.BAR)
    plan.filters = [FilterIntent(field="region", operator="eq", value="EMEA")]
    plan.sorting = [SortIntent(field="sales", direction="descending")]
    plan.warnings = ["limited sample"]
    original = plan.model_dump()

    renderable = VisualizationPlanMapper().map(plan)

    assert renderable.chart_type is RenderableChartType.BAR
    assert renderable.encodings[RenderChannel.X].field == "region"
    assert renderable.encodings[RenderChannel.Y].aggregation == "sum"
    assert renderable.aggregations == [
        RenderAggregation(measure="sales", function="sum")
    ]
    assert renderable.filters[0].model_dump() == {
        "field": "region",
        "operator": "eq",
        "value": "EMEA",
    }
    assert renderable.sorting[0].direction == "descending"
    assert renderable.renderer_metadata.plan_warnings == ["limited sample"]
    assert plan.model_dump() == original


@pytest.mark.parametrize(
    ("chart", "mark", "required_channel"),
    [
        (ChartType.BAR, "bar", "x"),
        (ChartType.HORIZONTAL_BAR, "bar", "y"),
        (ChartType.LINE, "line", "x"),
        (ChartType.SCATTER, "point", "x"),
        (ChartType.HISTOGRAM, "bar", "x"),
        (ChartType.PIE, "arc", "theta"),
        (ChartType.STACKED_BAR, "bar", "color"),
        (ChartType.TABLE, "text", "text"),
    ],
)
def test_vega_adapter_supports_every_chart(
    chart: ChartType,
    mark: str,
    required_channel: str,
) -> None:
    """Each Sprint 6 chart family produces its deterministic Vega construct."""
    specification = cast(
        dict[str, Any],
        VegaLiteAdapter().render(_renderable(chart)).specification,
    )

    assert specification["$schema"].endswith("vega-lite/v5.json")
    assert specification["data"] == {"name": "source"}
    assert specification["mark"] == {"type": mark}
    assert required_channel in specification["encoding"]
    if chart is ChartType.HISTOGRAM:
        assert specification["encoding"]["x"]["bin"] is True
        assert specification["encoding"]["y"]["aggregate"] == "count"
    if chart is ChartType.STACKED_BAR:
        assert specification["encoding"]["y"]["stack"] == "zero"


def test_vega_generation_is_deterministic_for_encoding_insertion_order() -> None:
    """Equivalent neutral inputs serialize to byte-identical Vega JSON."""
    first = _renderable(ChartType.BAR)
    reversed_encodings = dict(reversed(tuple(first.encodings.items())))
    second = first.model_copy(update={"encodings": reversed_encodings})

    first_spec = VegaLiteAdapter().render(first).specification
    second_spec = VegaLiteAdapter().render(second).specification

    def serialize(value: object) -> str:
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))

    assert serialize(first_spec) == serialize(second_spec)


def test_filters_and_sorting_map_to_vega() -> None:
    """Neutral filters and sorting are mapped without renderer-side inference."""
    plan = _plan(ChartType.BAR)
    plan.filters = [FilterIntent(field="region", operator="eq", value="EMEA")]
    plan.sorting = [SortIntent(field="sales", direction="descending")]

    specification = cast(
        dict[str, Any],
        VegaLiteAdapter().render(VisualizationPlanMapper().map(plan)).specification,
    )

    assert specification["transform"] == [
        {"filter": {"field": "region", "equal": "EMEA"}}
    ]
    assert specification["encoding"]["y"]["sort"] == "descending"


def test_registry_resolves_registered_adapter() -> None:
    """The default registry constructs Vega-Lite without selection conditionals."""
    registry = build_renderer_registry()

    assert registry.registered_names == frozenset({RendererName.VEGA_LITE})
    assert isinstance(registry.create(RendererName.VEGA_LITE), VegaLiteAdapter)


def test_registry_returns_structured_errors() -> None:
    """Duplicate and absent registrations expose stable issue codes."""
    registry = RendererRegistry()
    with pytest.raises(RendererRegistryError) as missing:
        registry.create(RendererName.VEGA_LITE)
    assert missing.value.issues[0].code == "renderer_not_registered"

    registry.register(RendererName.VEGA_LITE, VegaLiteAdapter)
    with pytest.raises(RendererRegistryError) as duplicate:
        registry.register(RendererName.VEGA_LITE, VegaLiteAdapter)
    assert duplicate.value.issues[0].code == "duplicate_renderer"


def test_missing_required_encoding_returns_structured_error() -> None:
    """Incomplete charts fail before Vega generation with affected fields."""
    complete = _renderable(ChartType.BAR)
    visualization = complete.model_copy(
        update={"encodings": {RenderChannel.X: complete.encodings[RenderChannel.X]}}
    )

    with pytest.raises(RendererValidationError) as error:
        VegaLiteAdapter().render(visualization)

    issue = next(
        issue for issue in error.value.issues if issue.code == "missing_encoding"
    )
    assert issue.affected_fields == ["encodings.y"]


def test_unsupported_chart_returns_structured_error() -> None:
    """Adapters reject malformed unknown chart values through the error contract."""
    visualization = RenderableVisualization.model_construct(
        chart_type=cast(RenderableChartType, "radar"),
        encodings={},
        aggregations=[],
        filters=[],
        sorting=[],
        renderer_metadata=RendererMetadata(
            source_state_id="state",
            source_confidence=0.8,
        ),
    )

    with pytest.raises(UnsupportedChartError) as error:
        VegaLiteAdapter().render(visualization)

    assert error.value.issues[0].code == "unsupported_chart"
    assert error.value.issues[0].affected_fields == ["chart_type"]


def test_incompatible_roles_and_aggregations_are_reported() -> None:
    """Mapping completeness is validated before renderer output is created."""
    visualization = _renderable(ChartType.BAR)
    invalid_y = RenderableEncoding(
        field="sales",
        role=RenderableEncodingRole.DIMENSION,
        aggregation="sum",
    )
    visualization = visualization.model_copy(
        update={
            "encodings": {
                **visualization.encodings,
                RenderChannel.Y: invalid_y,
            },
            "aggregations": [],
        }
    )

    with pytest.raises(RendererValidationError) as error:
        VegaLiteAdapter().render(visualization)

    assert {issue.code for issue in error.value.issues} == {
        "incompatible_encoding_role",
    }


def test_incomplete_aggregation_mapping_is_reported() -> None:
    """Declared aggregations must match the corresponding measure encoding."""
    visualization = _renderable(ChartType.BAR)
    incomplete_y = visualization.encodings[RenderChannel.Y].model_copy(
        update={"aggregation": None}
    )
    visualization = visualization.model_copy(
        update={
            "encodings": {
                **visualization.encodings,
                RenderChannel.Y: incomplete_y,
            }
        }
    )

    with pytest.raises(RendererValidationError) as error:
        VegaLiteAdapter().render(visualization)

    assert error.value.issues[0].code == "incomplete_aggregation_mapping"


def test_rendering_engine_maps_and_dispatches_explicit_renderer() -> None:
    """The public engine composes mapper and registry without a default adapter."""
    output = RenderingEngine().render(_plan(ChartType.LINE), RendererName.VEGA_LITE)

    assert output.renderer == "vega_lite"
    assert output.media_type == "application/vnd.vegalite.v5+json"
    assert output.specification["mark"] == {"type": "line"}
