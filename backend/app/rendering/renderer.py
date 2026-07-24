"""Public renderer-layer orchestration."""

from app.planning.plan import VisualizationPlan
from app.rendering.adapter import RendererName
from app.rendering.exceptions import RendererError
from app.rendering.mapper import VisualizationPlanMapper
from app.rendering.registry import RendererRegistry, build_renderer_registry
from app.rendering.specification import (
    AlternativeRendererOutput,
    RenderableVisualization,
    RendererOutput,
)
from app.visualizations import (
    VisualizationRegistry,
    VisualizationRegistryError,
    create_default_visualization_registry,
)
from app.visualizations.models import RendererConfiguration


class RenderingEngine:
    """Map plans and dispatch renderer-neutral specifications to adapters."""

    def __init__(
        self,
        mapper: VisualizationPlanMapper | None = None,
        registry: RendererRegistry | None = None,
        visualization_registry: VisualizationRegistry | None = None,
    ) -> None:
        """Initialize with explicit mapping and adapter registry collaborators."""
        self._mapper = mapper or VisualizationPlanMapper()
        self._registry = registry or build_renderer_registry()
        self._visualization_registry = (
            visualization_registry or create_default_visualization_registry()
        )

    def map_plan(self, plan: VisualizationPlan) -> RenderableVisualization:
        """Convert a VisualizationPlan into a renderer-neutral specification."""
        return self._mapper.map(plan)

    def render(
        self,
        plan: VisualizationPlan,
        renderer_name: RendererName,
    ) -> RendererOutput:
        """Map a plan and render it with the registry-selected adapter."""
        visualization = self.map_plan(plan)
        return self.render_visualization(visualization, renderer_name)

    def render_visualization(
        self,
        visualization: RenderableVisualization,
        renderer_name: RendererName,
    ) -> RendererOutput:
        """Render an existing neutral specification with the selected adapter."""
        adapter = self._registry.create(renderer_name)
        return adapter.render(visualization)

    def render_alternatives(
        self,
        plan: VisualizationPlan,
        renderer_name: RendererName = RendererName.VEGA_LITE,
    ) -> list[AlternativeRendererOutput]:
        """Render every compatible ranked alternative without rerunning planning."""
        alternatives: list[AlternativeRendererOutput] = []
        for recommendation in plan.recommendations:
            if recommendation.visualization_id == (
                plan.visualization_id or plan.recommended_chart.value
            ):
                continue
            try:
                plugin = self._visualization_registry.resolve(
                    recommendation.visualization_id
                )
                chart = type(plan.recommended_chart)(plugin.render().planning_chart)
                alternative_plan = _alternative_plan(
                    plan,
                    chart,
                    recommendation.visualization_id,
                    plugin.render(),
                )
                output = self.render(alternative_plan, renderer_name)
            except (VisualizationRegistryError, ValueError, RendererError):
                continue
            alternatives.append(
                AlternativeRendererOutput(
                    visualization_id=recommendation.visualization_id,
                    display_name=recommendation.display_name,
                    confidence=recommendation.confidence,
                    reason=recommendation.reason,
                    specification=output.specification,
                )
            )
        return alternatives


def _alternative_plan(
    plan: VisualizationPlan,
    chart: object,
    visualization_id: str,
    renderer_configuration: RendererConfiguration,
) -> VisualizationPlan:
    """Rebind existing fields to the channel roles required by a native chart."""
    from app.planning.plan import ChartType, EncodingRole

    if not isinstance(chart, ChartType):
        raise ValueError("Alternative chart must be a ChartType")
    encodings = tuple(plan.available_encodings) or tuple(
        encoding
        for encoding in (
            plan.x_encoding,
            plan.y_encoding,
            plan.color_encoding,
            plan.size_encoding,
            plan.facet_encoding,
        )
        if encoding is not None
    )
    dimensions = tuple(
        encoding for encoding in encodings if encoding.role is EncodingRole.DIMENSION
    )
    measures = tuple(
        encoding for encoding in encodings if encoding.role is EncodingRole.MEASURE
    )
    update: dict[str, object] = {
        "recommended_chart": chart,
        "visualization_id": visualization_id,
        "renderer_configuration": renderer_configuration,
        "x_encoding": None,
        "y_encoding": None,
        "color_encoding": None,
        "size_encoding": None,
        "facet_encoding": None,
        "recommendations": [],
    }
    if chart is ChartType.HORIZONTAL_BAR and dimensions and measures:
        update.update(x_encoding=measures[0], y_encoding=dimensions[0])
    elif (
        chart in {ChartType.BAR, ChartType.LINE, ChartType.PIE}
        and dimensions
        and measures
    ):
        update.update(x_encoding=dimensions[0], y_encoding=measures[0])
    elif chart is ChartType.STACKED_BAR and len(dimensions) > 1 and measures:
        update.update(
            x_encoding=dimensions[0],
            y_encoding=measures[0],
            color_encoding=dimensions[1],
        )
    elif chart is ChartType.SCATTER and len(measures) > 1:
        update.update(x_encoding=measures[0], y_encoding=measures[1])
    elif chart is ChartType.HISTOGRAM and measures:
        update.update(x_encoding=measures[0])
    elif chart is ChartType.TABLE and encodings:
        update.update(x_encoding=encodings[0])
    else:
        raise ValueError("Existing encodings cannot satisfy alternative chart")
    return plan.model_copy(update=update)
