"""Central deterministic mappings used by renderer adapters."""

from types import MappingProxyType

from app.rendering.specification import (
    RenderableChartType,
    RenderableEncodingRole,
    RenderChannel,
)

CHART_LABELS = MappingProxyType(
    {
        RenderableChartType.BAR: "Bar Chart",
        RenderableChartType.HORIZONTAL_BAR: "Horizontal Bar Chart",
        RenderableChartType.LINE: "Line Chart",
        RenderableChartType.SCATTER: "Scatter Plot",
        RenderableChartType.HISTOGRAM: "Histogram",
        RenderableChartType.PIE: "Pie Chart",
        RenderableChartType.STACKED_BAR: "Stacked Bar Chart",
        RenderableChartType.TABLE: "Table",
    }
)

VEGA_MARK_MAPPINGS = MappingProxyType(
    {
        RenderableChartType.BAR: "bar",
        RenderableChartType.HORIZONTAL_BAR: "bar",
        RenderableChartType.LINE: "line",
        RenderableChartType.SCATTER: "point",
        RenderableChartType.HISTOGRAM: "bar",
        RenderableChartType.PIE: "arc",
        RenderableChartType.STACKED_BAR: "bar",
        RenderableChartType.TABLE: "text",
    }
)

VEGA_AGGREGATION_MAPPINGS = MappingProxyType(
    {
        "sum": "sum",
        "average": "mean",
        "count": "count",
        "minimum": "min",
        "maximum": "max",
        "median": "median",
        "distinct_count": "distinct",
    }
)

REQUIRED_CHANNELS = MappingProxyType(
    {
        RenderableChartType.BAR: (RenderChannel.X, RenderChannel.Y),
        RenderableChartType.HORIZONTAL_BAR: (RenderChannel.X, RenderChannel.Y),
        RenderableChartType.LINE: (RenderChannel.X, RenderChannel.Y),
        RenderableChartType.SCATTER: (RenderChannel.X, RenderChannel.Y),
        RenderableChartType.HISTOGRAM: (RenderChannel.X,),
        RenderableChartType.PIE: (RenderChannel.X, RenderChannel.Y),
        RenderableChartType.STACKED_BAR: (RenderChannel.X, RenderChannel.Y),
        RenderableChartType.TABLE: (),
    }
)

EXPECTED_CHANNEL_ROLES = MappingProxyType(
    {
        RenderableChartType.BAR: {
            RenderChannel.X: RenderableEncodingRole.DIMENSION,
            RenderChannel.Y: RenderableEncodingRole.MEASURE,
        },
        RenderableChartType.HORIZONTAL_BAR: {
            RenderChannel.X: RenderableEncodingRole.MEASURE,
            RenderChannel.Y: RenderableEncodingRole.DIMENSION,
        },
        RenderableChartType.LINE: {
            RenderChannel.X: RenderableEncodingRole.DIMENSION,
            RenderChannel.Y: RenderableEncodingRole.MEASURE,
        },
        RenderableChartType.SCATTER: {
            RenderChannel.X: RenderableEncodingRole.MEASURE,
            RenderChannel.Y: RenderableEncodingRole.MEASURE,
        },
        RenderableChartType.HISTOGRAM: {
            RenderChannel.X: RenderableEncodingRole.MEASURE
        },
        RenderableChartType.PIE: {
            RenderChannel.X: RenderableEncodingRole.DIMENSION,
            RenderChannel.Y: RenderableEncodingRole.MEASURE,
        },
        RenderableChartType.STACKED_BAR: {
            RenderChannel.X: RenderableEncodingRole.DIMENSION,
            RenderChannel.Y: RenderableEncodingRole.MEASURE,
        },
        RenderableChartType.TABLE: {},
    }
)

SUPPORTED_CHANNELS = MappingProxyType(
    {
        RenderableChartType.BAR: frozenset(
            {RenderChannel.X, RenderChannel.Y, RenderChannel.COLOR, RenderChannel.FACET}
        ),
        RenderableChartType.HORIZONTAL_BAR: frozenset(
            {RenderChannel.X, RenderChannel.Y, RenderChannel.COLOR, RenderChannel.FACET}
        ),
        RenderableChartType.LINE: frozenset(
            {RenderChannel.X, RenderChannel.Y, RenderChannel.COLOR, RenderChannel.FACET}
        ),
        RenderableChartType.SCATTER: frozenset(RenderChannel),
        RenderableChartType.HISTOGRAM: frozenset({RenderChannel.X}),
        RenderableChartType.PIE: frozenset({RenderChannel.X, RenderChannel.Y}),
        RenderableChartType.STACKED_BAR: frozenset(
            {RenderChannel.X, RenderChannel.Y, RenderChannel.COLOR, RenderChannel.FACET}
        ),
        RenderableChartType.TABLE: frozenset(RenderChannel),
    }
)
