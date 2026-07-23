"""Public renderer-layer orchestration."""

from app.planning.plan import VisualizationPlan
from app.rendering.adapter import RendererName
from app.rendering.mapper import VisualizationPlanMapper
from app.rendering.registry import RendererRegistry, build_renderer_registry
from app.rendering.specification import RenderableVisualization, RendererOutput


class RenderingEngine:
    """Map plans and dispatch renderer-neutral specifications to adapters."""

    def __init__(
        self,
        mapper: VisualizationPlanMapper | None = None,
        registry: RendererRegistry | None = None,
    ) -> None:
        """Initialize with explicit mapping and adapter registry collaborators."""
        self._mapper = mapper or VisualizationPlanMapper()
        self._registry = registry or build_renderer_registry()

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
