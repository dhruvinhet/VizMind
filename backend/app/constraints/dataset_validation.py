"""Dataset-grounded validation for visualization plans."""

from app.constraints.models import IssueSeverity, RuleResult, ValidationIssue
from app.data.dataset import Dataset
from app.data.schema import Column, SemanticType
from app.planning.plan import ChartType, EncodingRole, VisualizationPlan

RULE_ID = "dataset_grounding"
NUMERIC_AGGREGATIONS = {"sum", "average", "minimum", "maximum", "median"}


def validate_plan_against_dataset(
    plan: VisualizationPlan,
    dataset: Dataset,
) -> RuleResult:
    """Verify every plan reference and role against the canonical schema."""
    columns = {column.name: column for column in dataset.schema.columns}
    issues: list[ValidationIssue] = []

    references = [
        ("x_encoding", plan.x_encoding),
        ("y_encoding", plan.y_encoding),
        ("color_encoding", plan.color_encoding),
        ("size_encoding", plan.size_encoding),
        ("facet_encoding", plan.facet_encoding),
    ]
    for location, encoding in references:
        if encoding is None:
            continue
        column = columns.get(encoding.field)
        if column is None:
            issues.append(_unknown_field(location, encoding.field))
            continue
        issues.extend(
            _role_issues(location, encoding.role, encoding.aggregation, column)
        )
        if (
            encoding.aggregation in NUMERIC_AGGREGATIONS
            and column.semantic_type is not SemanticType.NUMERIC
        ):
            issues.append(
                _error(
                    "aggregation_type_mismatch",
                    f"Aggregation '{encoding.aggregation}' requires a numeric field",
                    [f"{location}.field"],
                    "Choose a numeric field or a count aggregation",
                )
            )

    for index, aggregation in enumerate(plan.aggregation_plan):
        column = columns.get(aggregation.measure)
        location = f"aggregation_plan.{index}.measure"
        if column is None:
            issues.append(_unknown_field(location, aggregation.measure))
        elif (
            aggregation.function in NUMERIC_AGGREGATIONS
            and column.semantic_type is not SemanticType.NUMERIC
        ):
            issues.append(
                _error(
                    "aggregation_type_mismatch",
                    f"Aggregation '{aggregation.function}' requires a numeric field",
                    [location],
                    "Choose a numeric field or a count aggregation",
                )
            )

    for index, filter_intent in enumerate(plan.filters):
        column = columns.get(filter_intent.field)
        location = f"filters.{index}.field"
        if column is None:
            issues.append(_unknown_field(location, filter_intent.field))
        elif filter_intent.operator in {"gt", "gte", "lt", "lte", "between"} and (
            column.semantic_type not in {SemanticType.NUMERIC, SemanticType.TEMPORAL}
        ):
            issues.append(
                _error(
                    "filter_type_mismatch",
                    f"Filter '{filter_intent.operator}' is incompatible with field "
                    f"'{filter_intent.field}'",
                    [location],
                    "Use an equality filter or a numeric/temporal field",
                )
            )

    for index, sorting in enumerate(plan.sorting):
        if sorting.field not in columns:
            issues.append(_unknown_field(f"sorting.{index}.field", sorting.field))

    issues.extend(_chart_issues(plan, dataset, columns))
    return RuleResult(rule_id=RULE_ID, passed=not issues, issues=issues)


def _role_issues(
    location: str,
    role: EncodingRole,
    aggregation: str | None,
    column: Column,
) -> list[ValidationIssue]:
    if (
        role is EncodingRole.MEASURE
        and column.semantic_type is not SemanticType.NUMERIC
        and aggregation not in {"count", "distinct_count"}
    ):
        return [
            _error(
                "measure_type_mismatch",
                f"Measure field '{column.name}' is not numeric",
                [f"{location}.field"],
                "Choose a numeric measure or change the encoding role",
            )
        ]
    return []


def _chart_issues(
    plan: VisualizationPlan,
    dataset: Dataset,
    columns: dict[str, Column],
) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    if plan.recommended_chart is ChartType.LINE and plan.x_encoding is not None:
        column = columns.get(plan.x_encoding.field)
        if column is not None and column.semantic_type not in {
            SemanticType.TEMPORAL,
            SemanticType.NUMERIC,
        }:
            issues.append(
                _error(
                    "unordered_line_axis",
                    "Line charts require a temporal or numeric x-axis",
                    ["x_encoding.field"],
                    "Use a temporal field or select a bar/table visualization",
                )
            )
    if plan.recommended_chart is ChartType.PIE and plan.x_encoding is not None:
        column = columns.get(plan.x_encoding.field)
        if column is not None and column.cardinality > 20:
            issues.append(
                _error(
                    "excessive_pie_cardinality",
                    "Pie charts support at most 20 categories",
                    ["x_encoding.field"],
                    "Filter/group categories or use a bar/table visualization",
                )
            )
        measure = (
            columns.get(plan.y_encoding.field) if plan.y_encoding is not None else None
        )
        if (
            measure is not None
            and measure.statistics.numeric is not None
            and measure.statistics.numeric.minimum is not None
            and measure.statistics.numeric.minimum < 0
        ):
            issues.append(
                _error(
                    "negative_composition_measure",
                    "Pie charts cannot represent negative measure values",
                    ["y_encoding.field"],
                    "Filter negative values or use a bar/table visualization",
                )
            )
    if (
        plan.recommended_chart
        in {
            ChartType.BAR,
            ChartType.HORIZONTAL_BAR,
            ChartType.STACKED_BAR,
        }
        and plan.x_encoding is not None
    ):
        column = columns.get(plan.x_encoding.field)
        if column is not None and column.cardinality > 200:
            issues.append(
                _error(
                    "excessive_bar_cardinality",
                    "Bar charts support at most 200 categories",
                    ["x_encoding.field"],
                    "Filter/group categories or use a table visualization",
                )
            )
    if plan.recommended_chart is ChartType.STACKED_BAR:
        grouping_encoding = plan.color_encoding or plan.facet_encoding
        grouping = (
            columns.get(grouping_encoding.field)
            if grouping_encoding is not None
            else None
        )
        if grouping is not None and grouping.cardinality > 20:
            issues.append(
                _error(
                    "excessive_stack_cardinality",
                    "Stacked bars support at most 20 grouping categories",
                    ["color_encoding.field", "facet_encoding.field"],
                    "Filter/group the series or use a table visualization",
                )
            )
    if plan.recommended_chart is ChartType.SCATTER and dataset.row_count > 10_000:
        issues.append(
            _error(
                "scatter_mark_limit_exceeded",
                "Scatter plots support at most 10,000 source rows",
                ["recommended_chart"],
                "Filter or sample the dataset before plotting",
            )
        )
    return issues


def _unknown_field(location: str, field: str) -> ValidationIssue:
    return _error(
        "unknown_dataset_field",
        f"Field '{field}' does not exist in the dataset schema",
        [location],
        "Use an exact field from the dataset schema",
    )


def _error(
    code: str,
    message: str,
    affected_fields: list[str],
    suggested_fix: str,
) -> ValidationIssue:
    return ValidationIssue(
        rule_id=f"{RULE_ID}.{code}",
        severity=IssueSeverity.ERROR,
        message=message,
        affected_fields=affected_fields,
        suggested_fix=suggested_fix,
    )
