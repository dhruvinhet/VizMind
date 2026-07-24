"""Built-in visualization plugins expressed as declarative capabilities."""

# ruff: noqa: E501 -- one-line capability tuples remain diffable catalog records.

from collections.abc import Iterable
from typing import Any

from app.visualizations.base import DeclarativeVisualizationPlugin
from app.visualizations.models import (
    FieldRequirements,
    RendererConfiguration,
    VisualizationMetadata,
)
from app.visualizations.registry import VisualizationRegistry

type Definition = tuple[str, str, str, tuple[str, ...], int, int, Any, tuple[str, ...]]

DEFINITIONS: tuple[Definition, ...] = (
    # Comparison
    (
        "bar",
        "Bar Chart",
        "comparison",
        ("comparison", "ranking", "summary"),
        1,
        1,
        "bar",
        (),
    ),
    (
        "horizontal_bar",
        "Horizontal Bar",
        "comparison",
        ("comparison", "ranking"),
        1,
        1,
        "bar",
        (),
    ),
    ("grouped_bar", "Grouped Bar", "comparison", ("comparison",), 2, 1, "bar", ()),
    (
        "stacked_bar",
        "Stacked Bar",
        "comparison",
        ("comparison", "composition"),
        2,
        1,
        "bar",
        (),
    ),
    (
        "normalized_stacked_bar",
        "100% Stacked Bar",
        "comparison",
        ("composition",),
        2,
        1,
        "bar",
        (),
    ),
    (
        "lollipop",
        "Lollipop Chart",
        "comparison",
        ("comparison", "ranking"),
        1,
        1,
        {"type": "point", "filled": True},
        (),
    ),
    (
        "dot_plot",
        "Dot Plot",
        "comparison",
        ("comparison", "distribution"),
        1,
        1,
        "point",
        (),
    ),
    (
        "bullet",
        "Bullet Chart",
        "comparison",
        ("comparison", "summary"),
        1,
        2,
        "bar",
        (),
    ),
    (
        "waterfall",
        "Waterfall Chart",
        "comparison",
        ("comparison", "composition"),
        1,
        1,
        "bar",
        (),
    ),
    (
        "pareto",
        "Pareto Chart",
        "comparison",
        ("ranking", "distribution"),
        1,
        1,
        "bar",
        (),
    ),
    # Time series
    ("line", "Line Chart", "time_series", ("trend",), 1, 1, "line", ("temporal",)),
    (
        "multi_line",
        "Multi-Line Chart",
        "time_series",
        ("trend",),
        2,
        1,
        "line",
        ("temporal",),
    ),
    ("area", "Area Chart", "time_series", ("trend",), 1, 1, "area", ("temporal",)),
    (
        "stacked_area",
        "Stacked Area Chart",
        "time_series",
        ("trend", "composition"),
        2,
        1,
        "area",
        ("temporal",),
    ),
    (
        "step",
        "Step Chart",
        "time_series",
        ("trend",),
        1,
        1,
        {"type": "line", "interpolate": "step-after"},
        ("temporal",),
    ),
    (
        "spline",
        "Spline Chart",
        "time_series",
        ("trend",),
        1,
        1,
        {"type": "line", "interpolate": "monotone"},
        ("temporal",),
    ),
    (
        "timeline",
        "Timeline",
        "time_series",
        ("trend", "summary"),
        1,
        0,
        "point",
        ("temporal",),
    ),
    (
        "calendar_heatmap",
        "Calendar Heatmap",
        "time_series",
        ("trend", "distribution"),
        1,
        1,
        "rect",
        ("temporal",),
    ),
    # Distribution
    ("histogram", "Histogram", "distribution", ("distribution",), 0, 1, "bar", ()),
    (
        "box_plot",
        "Box Plot",
        "distribution",
        ("distribution", "comparison"),
        0,
        1,
        "boxplot",
        ("statistical",),
    ),
    (
        "violin",
        "Violin Plot",
        "distribution",
        ("distribution",),
        0,
        1,
        "area",
        ("statistical",),
    ),
    (
        "density",
        "Density Plot",
        "distribution",
        ("distribution",),
        0,
        1,
        "area",
        ("statistical",),
    ),
    ("strip", "Strip Plot", "distribution", ("distribution",), 0, 1, "tick", ()),
    ("beeswarm", "Beeswarm Plot", "distribution", ("distribution",), 0, 1, "point", ()),
    (
        "ecdf",
        "ECDF Plot",
        "distribution",
        ("distribution",),
        0,
        1,
        "line",
        ("statistical",),
    ),
    # Relationship
    ("scatter", "Scatter Plot", "relationship", ("correlation",), 0, 2, "point", ()),
    (
        "bubble",
        "Bubble Chart",
        "relationship",
        ("correlation",),
        0,
        3,
        {"type": "point", "filled": True},
        (),
    ),
    (
        "hexbin",
        "Hexbin Plot",
        "relationship",
        ("correlation", "distribution"),
        0,
        2,
        "rect",
        (),
    ),
    (
        "regression",
        "Regression Plot",
        "relationship",
        ("correlation",),
        0,
        2,
        "line",
        ("statistical",),
    ),
    (
        "correlation_matrix",
        "Correlation Matrix",
        "relationship",
        ("correlation", "summary"),
        0,
        3,
        "rect",
        ("matrix", "statistical"),
    ),
    (
        "pair_plot",
        "Pair Plot",
        "relationship",
        ("correlation", "summary"),
        0,
        3,
        "point",
        ("matrix",),
    ),
    # Composition and hierarchy
    ("pie", "Pie Chart", "composition", ("composition",), 1, 1, "arc", ()),
    (
        "donut",
        "Donut Chart",
        "composition",
        ("composition",),
        1,
        1,
        {"type": "arc", "innerRadius": 55},
        (),
    ),
    (
        "treemap",
        "Treemap",
        "hierarchy",
        ("composition", "hierarchy"),
        1,
        1,
        "rect",
        ("hierarchical",),
    ),
    (
        "sunburst",
        "Sunburst",
        "hierarchy",
        ("composition", "hierarchy"),
        2,
        1,
        "arc",
        ("hierarchical",),
    ),
    (
        "packed_bubble",
        "Packed Bubble",
        "composition",
        ("composition",),
        1,
        1,
        {"type": "circle", "filled": True},
        (),
    ),
    ("waffle", "Waffle Chart", "composition", ("composition",), 1, 1, "square", ()),
    (
        "icicle",
        "Icicle Diagram",
        "hierarchy",
        ("hierarchy",),
        2,
        1,
        "rect",
        ("hierarchical",),
    ),
    (
        "dendrogram",
        "Dendrogram",
        "hierarchy",
        ("hierarchy",),
        2,
        0,
        "rule",
        ("hierarchical",),
    ),
    # Matrix
    (
        "heatmap",
        "Heatmap",
        "matrix",
        ("correlation", "distribution", "summary"),
        2,
        1,
        "rect",
        ("matrix",),
    ),
    (
        "cluster_heatmap",
        "Cluster Heatmap",
        "matrix",
        ("correlation", "summary"),
        2,
        1,
        "rect",
        ("matrix", "hierarchical"),
    ),
    (
        "confusion_matrix",
        "Confusion Matrix",
        "matrix",
        ("classification", "summary"),
        2,
        1,
        "rect",
        ("matrix", "prediction"),
    ),
    # Flow and network
    (
        "sankey",
        "Sankey Diagram",
        "flow",
        ("flow", "composition"),
        2,
        1,
        "rule",
        ("network",),
    ),
    (
        "alluvial",
        "Alluvial Diagram",
        "flow",
        ("flow", "composition"),
        2,
        1,
        "area",
        ("network",),
    ),
    ("funnel", "Funnel Chart", "flow", ("flow", "comparison"), 1, 1, "bar", ()),
    (
        "force_directed",
        "Force Directed Graph",
        "network",
        ("network", "relationship"),
        2,
        0,
        "point",
        ("network",),
    ),
    (
        "network",
        "Network Graph",
        "network",
        ("network", "relationship"),
        2,
        0,
        "point",
        ("network",),
    ),
    (
        "chord",
        "Chord Diagram",
        "network",
        ("network", "flow"),
        2,
        1,
        "arc",
        ("network",),
    ),
    # Geographic
    (
        "choropleth",
        "Choropleth Map",
        "geographic",
        ("geographic", "comparison"),
        1,
        1,
        "geoshape",
        ("geographic",),
    ),
    (
        "bubble_map",
        "Bubble Map",
        "geographic",
        ("geographic", "correlation"),
        0,
        3,
        "circle",
        ("geographic",),
    ),
    (
        "symbol_map",
        "Symbol Map",
        "geographic",
        ("geographic",),
        0,
        2,
        "point",
        ("geographic",),
    ),
    (
        "density_map",
        "Density Map",
        "geographic",
        ("geographic", "distribution"),
        0,
        2,
        "rect",
        ("geographic",),
    ),
    # Statistical
    (
        "error_bar",
        "Error Bar Chart",
        "statistical",
        ("comparison", "statistical"),
        1,
        3,
        "errorbar",
        ("statistical",),
    ),
    (
        "confidence_interval",
        "Confidence Interval Plot",
        "statistical",
        ("statistical", "comparison"),
        1,
        3,
        "errorband",
        ("statistical",),
    ),
    (
        "roc_curve",
        "ROC Curve",
        "statistical",
        ("classification",),
        0,
        2,
        "line",
        ("prediction", "statistical"),
    ),
    (
        "precision_recall",
        "Precision Recall Curve",
        "statistical",
        ("classification",),
        0,
        2,
        "line",
        ("prediction", "statistical"),
    ),
    (
        "residual",
        "Residual Plot",
        "statistical",
        ("diagnostic", "correlation"),
        0,
        2,
        "point",
        ("prediction", "statistical"),
    ),
    (
        "qq",
        "QQ Plot",
        "statistical",
        ("distribution", "diagnostic"),
        0,
        2,
        "point",
        ("statistical",),
    ),
    # AI explainability
    (
        "feature_importance",
        "Feature Importance",
        "ai_explainability",
        ("explainability", "ranking"),
        1,
        1,
        "bar",
        ("explainability",),
    ),
    (
        "shap_summary",
        "SHAP Summary",
        "ai_explainability",
        ("explainability",),
        1,
        2,
        "point",
        ("explainability",),
    ),
    (
        "shap_waterfall",
        "SHAP Waterfall",
        "ai_explainability",
        ("explainability",),
        1,
        1,
        "bar",
        ("explainability",),
    ),
    (
        "shap_dependence",
        "SHAP Dependence",
        "ai_explainability",
        ("explainability", "correlation"),
        0,
        2,
        "point",
        ("explainability",),
    ),
    (
        "pca_projection",
        "PCA Projection",
        "ai_explainability",
        ("projection", "correlation"),
        0,
        2,
        "point",
        ("embedding",),
    ),
    (
        "tsne_projection",
        "t-SNE Projection",
        "ai_explainability",
        ("projection", "correlation"),
        0,
        2,
        "point",
        ("embedding",),
    ),
    (
        "umap_projection",
        "UMAP Projection",
        "ai_explainability",
        ("projection", "correlation"),
        0,
        2,
        "point",
        ("embedding",),
    ),
    ("table", "Data Table", "table", ("summary", "table"), 1, 0, "text", ()),
)


def create_default_visualization_registry(
    *, discover: bool = True
) -> VisualizationRegistry:
    registry = VisualizationRegistry()
    by_category: dict[str, list[str]] = {}
    for definition in DEFINITIONS:
        by_category.setdefault(definition[2], []).append(definition[0])
    for definition in DEFINITIONS:
        registry.register(_plugin(definition, by_category[definition[2]]))
    if discover:
        registry.discover()
    return registry


def _plugin(
    definition: Definition,
    category_peers: Iterable[str],
) -> DeclarativeVisualizationPlugin:
    identifier, display, category, tasks, dimensions, measures, mark, capabilities = (
        definition
    )
    maximum_categories = 20 if category in {"composition", "hierarchy"} else 200
    metadata = VisualizationMetadata(
        visualization_id=identifier,
        display_name=display,
        description=f"{display} for validated {category.replace('_', ' ')} analysis.",
        category=category,
        supported_tasks=tasks,
        field_requirements=FieldRequirements(
            required_dimensions=dimensions,
            required_measures=measures,
            optional_fields=("color", "size", "facet", "label", "tooltip"),
            supported_data_types=(
                "identifier",
                "categorical",
                "ordinal",
                "numeric",
                "temporal",
                "geographic",
            ),
            supported_aggregations=(
                "sum",
                "average",
                "count",
                "distinct_count",
                "minimum",
                "maximum",
                "median",
            ),
        ),
        maximum_recommended_categories=maximum_categories,
        strengths=(
            f"Purpose-built for {category.replace('_', ' ')} analysis",
            "Deterministically scored and validated",
        ),
        weaknesses=(
            "Effectiveness depends on field quality and cardinality",
            "Large datasets may require aggregation or sampling",
        ),
        accessibility_summary=(
            f"{display} includes a textual summary and must not rely on color alone."
        ),
        renderer_configuration=RendererConfiguration(
            planning_chart=_planning_chart(identifier, category, dimensions, measures),
            mark=mark,
            options={"strategy": _strategy(identifier), "category": category},
        ),
        capabilities=capabilities,
    )
    alternatives = tuple(item for item in category_peers if item != identifier)[:3]
    return DeclarativeVisualizationPlugin(metadata, alternatives=alternatives)


def _planning_chart(
    identifier: str,
    category: str,
    dimensions: int,
    measures: int,
) -> str:
    """Declare the legacy symbolic encoding shape used by a plugin."""
    if identifier == "table" or measures == 0:
        return "table"
    if identifier == "horizontal_bar":
        return "horizontal_bar"
    if identifier in {"pie", "donut", "sunburst", "chord"}:
        return "pie"
    if category == "time_series":
        return "line"
    if dimensions == 0 and measures == 1:
        return "histogram"
    if dimensions == 0 and measures >= 2:
        return "scatter"
    if dimensions >= 2:
        return "stacked_bar"
    return "bar"


def _strategy(identifier: str) -> str:
    """Return a reusable Vega construction strategy declared by the plugin."""
    strategies = {
        "histogram": "histogram",
        "pie": "arc",
        "donut": "arc",
        "normalized_stacked_bar": "normalized_stack",
        "density": "density",
        "violin": "density",
        "ecdf": "ecdf",
        "regression": "regression",
        "pareto": "pareto",
        "lollipop": "lollipop",
        "waterfall": "waterfall",
        "calendar_heatmap": "calendar",
        "correlation_matrix": "matrix",
        "cluster_heatmap": "matrix",
        "confusion_matrix": "matrix",
        "heatmap": "matrix",
        "box_plot": "boxplot",
        "error_bar": "errorbar",
        "confidence_interval": "errorband",
        "table": "table",
    }
    return strategies.get(identifier, "standard")
