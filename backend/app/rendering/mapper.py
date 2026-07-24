"""Integration boundary from planning output to renderer-neutral input."""

from app.planning.plan import VisualizationPlan
from app.rendering.mappings import CHART_LABELS
from app.rendering.specification import (
    RenderableChartType,
    RenderableEncoding,
    RenderableEncodingRole,
    RenderableVisualization,
    RenderAggregation,
    RenderChannel,
    RendererMetadata,
    RenderFilter,
    RenderSort,
)


class VisualizationPlanMapper:
    """Deterministically copy a plan into a renderer-neutral specification."""

    def map(self, plan: VisualizationPlan) -> RenderableVisualization:
        """Map every renderer-relevant plan field without mutating the plan."""
        encodings = {
            channel: RenderableEncoding(
                field=encoding.field,
                role=RenderableEncodingRole(encoding.role.value),
                aggregation=encoding.aggregation,
            )
            for channel, encoding in (
                (RenderChannel.X, plan.x_encoding),
                (RenderChannel.Y, plan.y_encoding),
                (RenderChannel.COLOR, plan.color_encoding),
                (RenderChannel.SIZE, plan.size_encoding),
                (RenderChannel.FACET, plan.facet_encoding),
            )
            if encoding is not None
        }
        chart_type = RenderableChartType(plan.recommended_chart.value)
        chart_label = next(
            (
                item.display_name
                for item in plan.recommendations
                if item.visualization_id == plan.visualization_id
            ),
            CHART_LABELS[chart_type],
        )
        task_label = plan.task.replace("_", " ").strip().title()
        return RenderableVisualization(
            chart_type=chart_type,
            visualization_id=plan.visualization_id,
            renderer_configuration=plan.renderer_configuration,
            encodings=encodings,
            available_encodings=tuple(
                RenderableEncoding(
                    field=encoding.field,
                    role=RenderableEncodingRole(encoding.role.value),
                    aggregation=encoding.aggregation,
                )
                for encoding in plan.available_encodings
            ),
            aggregations=[
                RenderAggregation(
                    measure=aggregation.measure,
                    function=aggregation.function,
                    alias=aggregation.alias,
                )
                for aggregation in plan.aggregation_plan
            ],
            filters=[
                RenderFilter(
                    field=filter_intent.field,
                    operator=filter_intent.operator,
                    value=filter_intent.value,
                )
                for filter_intent in plan.filters
            ],
            sorting=[
                RenderSort(field=sort.field, direction=sort.direction)
                for sort in plan.sorting
            ],
            title=f"{task_label} - {chart_label}",
            description=f"Renderer-neutral specification for {chart_label.lower()}.",
            renderer_metadata=RendererMetadata(
                source_state_id=plan.planner_metadata.selected_state_id,
                source_confidence=plan.confidence,
                plan_warnings=list(plan.warnings),
            ),
        )
