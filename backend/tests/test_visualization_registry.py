"""Visualization registry, plugin, ranking, and alternative rendering tests."""

from pathlib import Path

import pytest

from app.data.analyzer import DatasetAnalyzer
from app.data.dataset import Dataset
from app.models.intent import AggregationIntent, IntentTensor
from app.planning.planner import PlanningEngine
from app.rendering.adapter import RendererName, VegaLiteAdapter
from app.rendering.renderer import RenderingEngine
from app.rendering.specification import (
    RenderableChartType,
    RenderableEncoding,
    RenderableEncodingRole,
    RenderableVisualization,
    RenderChannel,
    RendererMetadata,
)
from app.visualizations import (
    VisualizationRankingEngine,
    VisualizationRegistryError,
    create_default_visualization_registry,
    detect_dataset_capabilities,
)
from app.visualizations.catalog import DEFINITIONS


def _dataset(tmp_path: Path) -> Dataset:
    source = tmp_path / "sales.csv"
    source.write_text(
        "region,product,revenue\nNorth,A,12\nSouth,B,18\nNorth,B,20\n",
        encoding="utf-8",
    )
    return DatasetAnalyzer().analyze(source)


def _intent() -> IntentTensor:
    return IntentTensor(
        original_query="Compare total revenue by region.",
        task="comparison",
        measures=["revenue"],
        dimensions=["region"],
        aggregations=[AggregationIntent(measure="revenue", function="sum")],
        confidence=1.0,
    )


def test_catalog_registers_complete_unique_visualization_capabilities() -> None:
    registry = create_default_visualization_registry(discover=False)
    plugins = registry.installed()

    assert len(plugins) == 66
    identifiers = [plugin.metadata.visualization_id for plugin in plugins]
    assert len(identifiers) == len(set(identifiers))
    assert {"bar", "treemap", "sankey", "choropleth", "shap_summary"} <= set(
        identifiers
    )
    assert all(plugin.metadata.strengths for plugin in plugins)
    assert all(plugin.metadata.weaknesses for plugin in plugins)
    assert all(plugin.metadata.accessibility_summary for plugin in plugins)


def test_registry_rejects_duplicate_visualization_ids() -> None:
    source = create_default_visualization_registry(discover=False)
    target = create_default_visualization_registry(discover=False)

    with pytest.raises(VisualizationRegistryError, match="already registered"):
        target.register(source.resolve("bar"))


def test_dataset_capability_detection_is_schema_driven(tmp_path: Path) -> None:
    capabilities = detect_dataset_capabilities(_dataset(tmp_path))

    assert capabilities.geographic_fields == ("region",)
    assert capabilities.currency_fields == ("revenue",)
    assert capabilities.continuous_fields == ("revenue",)


def test_ranking_is_deterministic_and_validation_aware(tmp_path: Path) -> None:
    registry = create_default_visualization_registry(discover=False)
    ranking = VisualizationRankingEngine(registry)

    first = ranking.rank(_intent(), _dataset(tmp_path), limit=8)
    second = ranking.rank(_intent(), _dataset(tmp_path), limit=8)

    assert first == second
    assert first
    assert all(item.confidence > 0 for item in first)
    assert all(item.reason for item in first)
    assert "scatter" not in {item.visualization_id for item in first}


def test_planner_returns_ranked_native_recommendations_and_specs(
    tmp_path: Path,
) -> None:
    plan, _ = PlanningEngine().plan(_intent(), _dataset(tmp_path))
    output = RenderingEngine().render(plan, RendererName.VEGA_LITE)
    alternatives = RenderingEngine().render_alternatives(
        plan,
        RendererName.VEGA_LITE,
    )

    assert plan.recommendations
    assert plan.recommendations[0].visualization_id == plan.visualization_id
    assert plan.visualization_id == "bar"
    assert output.specification
    assert all(item.specification for item in alternatives)


def test_planner_can_select_and_render_a_non_legacy_visualization(
    tmp_path: Path,
) -> None:
    intent = IntentTensor(
        original_query="Show the distribution of revenue.",
        task="distribution",
        measures=["revenue"],
        confidence=1.0,
    )

    plan, _ = PlanningEngine().plan(intent, _dataset(tmp_path))
    output = RenderingEngine().render(plan, RendererName.VEGA_LITE)

    assert plan.recommended_chart.value == "histogram"
    assert plan.visualization_id == "box_plot"
    assert output.specification["mark"] == {"type": "boxplot"}


@pytest.mark.parametrize("visualization_id", [item[0] for item in DEFINITIONS])
def test_every_builtin_plugin_produces_a_deterministic_renderer_specification(
    visualization_id: str,
) -> None:
    registry = create_default_visualization_registry(discover=False)
    plugin = registry.resolve(visualization_id)
    configuration = plugin.render()
    chart = RenderableChartType(configuration.planning_chart)
    dimension_one = RenderableEncoding(
        field="category", role=RenderableEncodingRole.DIMENSION
    )
    dimension_two = RenderableEncoding(
        field="series", role=RenderableEncodingRole.DIMENSION
    )
    measure_one = RenderableEncoding(field="value", role=RenderableEncodingRole.MEASURE)
    measure_two = RenderableEncoding(
        field="value_two", role=RenderableEncodingRole.MEASURE
    )
    measure_three = RenderableEncoding(
        field="value_three", role=RenderableEncodingRole.MEASURE
    )
    encodings = {
        RenderableChartType.BAR: {
            RenderChannel.X: dimension_one,
            RenderChannel.Y: measure_one,
        },
        RenderableChartType.HORIZONTAL_BAR: {
            RenderChannel.X: measure_one,
            RenderChannel.Y: dimension_one,
        },
        RenderableChartType.LINE: {
            RenderChannel.X: dimension_one,
            RenderChannel.Y: measure_one,
        },
        RenderableChartType.HISTOGRAM: {RenderChannel.X: measure_one},
        RenderableChartType.SCATTER: {
            RenderChannel.X: measure_one,
            RenderChannel.Y: measure_two,
        },
        RenderableChartType.STACKED_BAR: {
            RenderChannel.X: dimension_one,
            RenderChannel.Y: measure_one,
            RenderChannel.COLOR: dimension_two,
        },
        RenderableChartType.PIE: {
            RenderChannel.X: dimension_one,
            RenderChannel.Y: measure_one,
        },
        RenderableChartType.TABLE: {RenderChannel.X: dimension_one},
    }[chart]
    renderable = RenderableVisualization(
        chart_type=chart,
        visualization_id=visualization_id,
        renderer_configuration=configuration,
        encodings=encodings,
        available_encodings=(
            dimension_one,
            dimension_two,
            measure_one,
            measure_two,
            measure_three,
        ),
        title=plugin.metadata.display_name,
        renderer_metadata=RendererMetadata(
            source_state_id="test-state", source_confidence=1.0
        ),
    )

    first = VegaLiteAdapter().render(renderable)
    second = VegaLiteAdapter().render(renderable)

    assert first == second
    assert first.specification["data"] == {"name": "source"}
    assert "encoding" in first.specification or "layer" in first.specification
