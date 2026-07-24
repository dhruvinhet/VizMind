"""Independent centralized symbolic validation rules."""

from abc import ABC, abstractmethod
from collections import defaultdict
from typing import ClassVar

from app.constraints.models import IssueSeverity, RuleResult, ValidationIssue
from app.planning.heuristics import ENCODING_EXPECTATIONS
from app.planning.plan import ChartType, EncodingRole, EncodingSpec, VisualizationPlan
from app.planning.rules import TASK_CHART_RULES, SymbolicRuleSet

EncodingEntry = tuple[str, EncodingSpec]


def _encodings(plan: VisualizationPlan) -> tuple[EncodingEntry, ...]:
    return tuple(
        (channel, encoding)
        for channel, encoding in (
            ("x_encoding", plan.x_encoding),
            ("y_encoding", plan.y_encoding),
            ("color_encoding", plan.color_encoding),
            ("size_encoding", plan.size_encoding),
            ("facet_encoding", plan.facet_encoding),
        )
        if encoding is not None
    )


class ValidationRule(ABC):
    """Contract for one independently executable symbolic validation rule."""

    rule_id: ClassVar[str]
    priority: ClassVar[int]

    @abstractmethod
    def evaluate(self, plan: VisualizationPlan) -> RuleResult:
        """Validate a plan without modifying it."""

    def _result(self, *issues: ValidationIssue) -> RuleResult:
        return RuleResult(
            rule_id=self.rule_id,
            passed=not issues,
            issues=list(issues),
        )

    def _issue(
        self,
        severity: IssueSeverity,
        message: str,
        affected_fields: list[str],
        suggested_fix: str,
    ) -> ValidationIssue:
        return ValidationIssue(
            rule_id=self.rule_id,
            severity=severity,
            message=message,
            affected_fields=affected_fields,
            suggested_fix=suggested_fix,
        )


class EmptyVisualizationRule(ValidationRule):
    """Reject plans that assign no data field to any encoding."""

    rule_id = "empty_visualization"
    priority = 10

    def evaluate(self, plan: VisualizationPlan) -> RuleResult:
        """Require at least one populated encoding channel."""
        if _encodings(plan):
            return self._result()
        return self._result(
            self._issue(
                IssueSeverity.ERROR,
                "Visualization contains no encoded data fields",
                [
                    "x_encoding",
                    "y_encoding",
                    "color_encoding",
                    "size_encoding",
                    "facet_encoding",
                ],
                "Assign at least one dimension or measure to an encoding channel",
            )
        )


class ChartCompatibilityRule(ValidationRule):
    """Check the selected chart against centralized task preferences."""

    rule_id = "chart_compatibility"
    priority = 20

    def __init__(self) -> None:
        """Initialize task normalization from the symbolic planner rules."""
        self._rules = SymbolicRuleSet()

    def evaluate(self, plan: VisualizationPlan) -> RuleResult:
        """Warn when a chart is outside the task's preferred chart set."""
        task = self._rules.normalize_task(plan.task)
        compatible = TASK_CHART_RULES.get(task)
        if compatible is None or plan.recommended_chart in compatible:
            return self._result()
        expected = ", ".join(chart.value for chart in compatible)
        return self._result(
            self._issue(
                IssueSeverity.WARNING,
                f"Chart '{plan.recommended_chart.value}' is not preferred for '{task}'",
                ["task", "recommended_chart"],
                f"Use one of the preferred chart families: {expected}",
            )
        )


class MissingAxisEncodingsRule(ValidationRule):
    """Require chart-specific x and y encodings."""

    rule_id = "missing_axis_encodings"
    priority = 30

    def evaluate(self, plan: VisualizationPlan) -> RuleResult:
        """Emit one issue for each required but absent axis."""
        expected_x, expected_y = ENCODING_EXPECTATIONS[plan.recommended_chart]
        issues: list[ValidationIssue] = []
        if expected_x is not None and plan.x_encoding is None:
            issues.append(
                self._issue(
                    IssueSeverity.ERROR,
                    "Selected chart requires an x-axis encoding",
                    ["x_encoding", "recommended_chart"],
                    f"Assign a {expected_x.value} to x_encoding",
                )
            )
        if expected_y is not None and plan.y_encoding is None:
            issues.append(
                self._issue(
                    IssueSeverity.ERROR,
                    "Selected chart requires a y-axis encoding",
                    ["y_encoding", "recommended_chart"],
                    f"Assign a {expected_y.value} to y_encoding",
                )
            )
        return self._result(*issues)


class DimensionMeasureCompatibilityRule(ValidationRule):
    """Check axis encoding roles against chart expectations."""

    rule_id = "dimension_measure_compatibility"
    priority = 40

    def evaluate(self, plan: VisualizationPlan) -> RuleResult:
        """Reject populated axes with incompatible semantic roles."""
        expected_x, expected_y = ENCODING_EXPECTATIONS[plan.recommended_chart]
        issues: list[ValidationIssue] = []
        for channel, encoding, expected_role in (
            ("x_encoding", plan.x_encoding, expected_x),
            ("y_encoding", plan.y_encoding, expected_y),
        ):
            if (
                encoding is not None
                and expected_role is not None
                and encoding.role is not expected_role
            ):
                issues.append(
                    self._issue(
                        IssueSeverity.ERROR,
                        f"{channel} has role '{encoding.role.value}' but requires "
                        f"'{expected_role.value}'",
                        [channel, "recommended_chart"],
                        f"Assign a {expected_role.value} field to {channel}",
                    )
                )
        return self._result(*issues)


class DuplicateEncodingRule(ValidationRule):
    """Detect fields assigned to multiple encoding channels."""

    rule_id = "duplicate_encodings"
    priority = 50

    def evaluate(self, plan: VisualizationPlan) -> RuleResult:
        """Reject duplicate field usage across populated encodings."""
        channels_by_field: dict[str, list[tuple[str, EncodingSpec]]] = defaultdict(list)
        for channel, encoding in _encodings(plan):
            channels_by_field[encoding.field].append((channel, encoding))
        issues = [
            self._issue(
                IssueSeverity.ERROR,
                f"Field '{field}' is assigned to multiple encoding channels",
                [channel for channel, _ in assignments],
                "Use each data field in only one encoding channel",
            )
            for field, assignments in sorted(channels_by_field.items())
            if len(assignments) > 1 and not _is_count_grouping(assignments)
        ]
        return self._result(*issues)


def _is_count_grouping(assignments: list[tuple[str, EncodingSpec]]) -> bool:
    """Allow one category to group rows while also supplying their count."""
    measures = [
        encoding
        for _, encoding in assignments
        if encoding.role is EncodingRole.MEASURE
    ]
    dimensions = [
        encoding
        for _, encoding in assignments
        if encoding.role is EncodingRole.DIMENSION
    ]
    return (
        len(measures) == 1
        and bool(dimensions)
        and measures[0].aggregation in {"count", "distinct_count"}
    )


class InvalidAggregationRule(ValidationRule):
    """Detect semantically invalid or conflicting aggregation declarations."""

    rule_id = "invalid_aggregation"
    priority = 60

    def evaluate(self, plan: VisualizationPlan) -> RuleResult:
        """Reject aggregation on dimensions and conflicting measure functions."""
        issues: list[ValidationIssue] = []
        for channel, encoding in _encodings(plan):
            if encoding.role is EncodingRole.DIMENSION and encoding.aggregation:
                issues.append(
                    self._issue(
                        IssueSeverity.ERROR,
                        f"Dimension '{encoding.field}' cannot be aggregated",
                        [channel],
                        "Remove aggregation from the dimension encoding",
                    )
                )

        functions_by_measure: dict[str, set[str]] = defaultdict(set)
        for aggregation in plan.aggregation_plan:
            functions_by_measure[aggregation.measure].add(aggregation.function)
        for measure, functions in sorted(functions_by_measure.items()):
            if len(functions) > 1:
                issues.append(
                    self._issue(
                        IssueSeverity.ERROR,
                        f"Measure '{measure}' has conflicting aggregation functions",
                        ["aggregation_plan"],
                        "Keep one aggregation function for each measure",
                    )
                )
        return self._result(*issues)


class AggregationCompatibilityRule(ValidationRule):
    """Check aggregation plans against encoded measures."""

    rule_id = "aggregation_compatibility"
    priority = 70

    def evaluate(self, plan: VisualizationPlan) -> RuleResult:
        """Require aggregation entries and encoded measures to agree."""
        measure_encodings = {
            encoding.field: (channel, encoding)
            for channel, encoding in _encodings(plan)
            if encoding.role is EncodingRole.MEASURE
        }
        planned = {
            aggregation.measure: aggregation.function
            for aggregation in plan.aggregation_plan
        }
        issues: list[ValidationIssue] = []

        for measure, function in sorted(planned.items()):
            encoded = measure_encodings.get(measure)
            if encoded is None:
                issues.append(
                    self._issue(
                        IssueSeverity.ERROR,
                        f"Aggregated measure '{measure}' is not encoded",
                        ["aggregation_plan"],
                        "Encode the measure or remove its aggregation entry",
                    )
                )
            elif encoded[1].aggregation != function:
                issues.append(
                    self._issue(
                        IssueSeverity.ERROR,
                        f"Aggregation for '{measure}' does not match its encoding",
                        ["aggregation_plan", encoded[0]],
                        f"Use aggregation '{function}' on the encoded measure",
                    )
                )

        for measure, (channel, encoding) in sorted(measure_encodings.items()):
            if encoding.aggregation is not None and measure not in planned:
                issues.append(
                    self._issue(
                        IssueSeverity.ERROR,
                        f"Encoded aggregation for '{measure}' is absent from the plan",
                        [channel, "aggregation_plan"],
                        "Add the matching aggregation entry or remove the "
                        "encoding aggregation",
                    )
                )
        return self._result(*issues)


class ScatterRequirementsRule(ValidationRule):
    """Require two distinct measure axes for scatter charts."""

    rule_id = "scatter_requirements"
    priority = 80

    def evaluate(self, plan: VisualizationPlan) -> RuleResult:
        """Validate scatter x and y as distinct measures."""
        if plan.recommended_chart is not ChartType.SCATTER:
            return self._result()
        axes = (plan.x_encoding, plan.y_encoding)
        valid = (
            all(axis is not None and axis.role is EncodingRole.MEASURE for axis in axes)
            and axes[0] is not None
            and axes[1] is not None
            and axes[0].field != axes[1].field
        )
        if valid:
            return self._result()
        return self._result(
            self._issue(
                IssueSeverity.ERROR,
                "Scatter charts require two distinct measure encodings",
                ["x_encoding", "y_encoding"],
                "Assign a different measure to each axis",
            )
        )


class HistogramRequirementsRule(ValidationRule):
    """Require exactly one measure for histogram charts."""

    rule_id = "histogram_requirements"
    priority = 90

    def evaluate(self, plan: VisualizationPlan) -> RuleResult:
        """Validate histogram measure cardinality and x-axis placement."""
        if plan.recommended_chart is not ChartType.HISTOGRAM:
            return self._result()
        measure_fields = {
            encoding.field
            for _, encoding in _encodings(plan)
            if encoding.role is EncodingRole.MEASURE
        }
        valid = (
            len(measure_fields) == 1
            and plan.x_encoding is not None
            and plan.x_encoding.role is EncodingRole.MEASURE
        )
        if valid:
            return self._result()
        return self._result(
            self._issue(
                IssueSeverity.ERROR,
                "Histogram charts require exactly one x-axis measure",
                ["x_encoding", "y_encoding", "recommended_chart"],
                "Keep one measure on x_encoding and remove other measure encodings",
            )
        )


class PieRequirementsRule(ValidationRule):
    """Require one measure and one dimension for pie charts."""

    rule_id = "pie_requirements"
    priority = 100

    def evaluate(self, plan: VisualizationPlan) -> RuleResult:
        """Validate pie measure and dimension cardinality."""
        if plan.recommended_chart is not ChartType.PIE:
            return self._result()
        encodings = _encodings(plan)
        measures = {
            encoding.field
            for _, encoding in encodings
            if encoding.role is EncodingRole.MEASURE
        }
        dimensions = {
            encoding.field
            for _, encoding in encodings
            if encoding.role is EncodingRole.DIMENSION
        }
        if len(measures) == 1 and len(dimensions) == 1:
            return self._result()
        return self._result(
            self._issue(
                IssueSeverity.ERROR,
                "Pie charts require one measure and one dimension",
                [
                    "x_encoding",
                    "y_encoding",
                    "color_encoding",
                    "size_encoding",
                    "facet_encoding",
                ],
                "Keep exactly one measure and one dimension encoding",
            )
        )


class StackedBarGroupingRule(ValidationRule):
    """Require a grouping dimension for stacked bar charts."""

    rule_id = "stacked_bar_grouping"
    priority = 110

    def evaluate(self, plan: VisualizationPlan) -> RuleResult:
        """Require a dimension on color or facet for stacking groups."""
        if plan.recommended_chart is not ChartType.STACKED_BAR:
            return self._result()
        grouping = (plan.color_encoding, plan.facet_encoding)
        if any(
            encoding is not None and encoding.role is EncodingRole.DIMENSION
            for encoding in grouping
        ):
            return self._result()
        return self._result(
            self._issue(
                IssueSeverity.ERROR,
                "Stacked bar charts require a grouping dimension",
                ["color_encoding", "facet_encoding"],
                "Assign a grouping dimension to color or facet",
            )
        )


class TrendOrderedXAxisRule(ValidationRule):
    """Require a dimension-based ordered x-axis for trend tasks."""

    rule_id = "trend_ordered_x_axis"
    priority = 120

    def __init__(self) -> None:
        """Initialize task normalization from the symbolic planner rules."""
        self._rules = SymbolicRuleSet()

    def evaluate(self, plan: VisualizationPlan) -> RuleResult:
        """Validate the semantic role used for a trend x-axis."""
        if self._rules.normalize_task(plan.task) != "trend":
            return self._result()
        if (
            plan.x_encoding is not None
            and plan.x_encoding.role is EncodingRole.DIMENSION
        ):
            return self._result()
        return self._result(
            self._issue(
                IssueSeverity.ERROR,
                "Trend tasks require an ordered dimension on the x-axis",
                ["task", "x_encoding"],
                "Assign the ordered or temporal dimension to x_encoding",
            )
        )


class UnsupportedEncodingCombinationRule(ValidationRule):
    """Reject encoding channels unsupported by a chart family."""

    rule_id = "unsupported_encoding_combinations"
    priority = 130

    _supported_channels: ClassVar[dict[ChartType, frozenset[str]]] = {
        ChartType.BAR: frozenset(
            {"x_encoding", "y_encoding", "color_encoding", "facet_encoding"}
        ),
        ChartType.HORIZONTAL_BAR: frozenset(
            {"x_encoding", "y_encoding", "color_encoding", "facet_encoding"}
        ),
        ChartType.LINE: frozenset(
            {"x_encoding", "y_encoding", "color_encoding", "facet_encoding"}
        ),
        ChartType.HISTOGRAM: frozenset({"x_encoding"}),
        ChartType.SCATTER: frozenset(
            {
                "x_encoding",
                "y_encoding",
                "color_encoding",
                "size_encoding",
                "facet_encoding",
            }
        ),
        ChartType.STACKED_BAR: frozenset(
            {"x_encoding", "y_encoding", "color_encoding", "facet_encoding"}
        ),
        ChartType.PIE: frozenset({"x_encoding", "y_encoding"}),
        ChartType.TABLE: frozenset(
            {
                "x_encoding",
                "y_encoding",
                "color_encoding",
                "size_encoding",
                "facet_encoding",
            }
        ),
    }

    def evaluate(self, plan: VisualizationPlan) -> RuleResult:
        """Reject populated channels outside the chart's supported set."""
        supported = self._supported_channels[plan.recommended_chart]
        unsupported = [
            channel for channel, _ in _encodings(plan) if channel not in supported
        ]
        if not unsupported:
            return self._result()
        return self._result(
            self._issue(
                IssueSeverity.ERROR,
                "Chart uses an unsupported combination of encoding channels",
                unsupported,
                "Remove encodings unsupported by the selected chart family",
            )
        )


class ConfidenceSanityRule(ValidationRule):
    """Validate the plan confidence range and flag low-confidence plans."""

    rule_id = "confidence_sanity"
    priority = 140

    def evaluate(self, plan: VisualizationPlan) -> RuleResult:
        """Reject invalid confidence and recommend review below 0.5."""
        if not 0.0 <= plan.confidence <= 1.0:
            return self._result(
                self._issue(
                    IssueSeverity.ERROR,
                    "Plan confidence is outside the normalized range",
                    ["confidence"],
                    "Set confidence to a value between 0 and 1",
                )
            )
        if plan.confidence < 0.5:
            return self._result(
                self._issue(
                    IssueSeverity.RECOMMENDATION,
                    "Plan confidence is low",
                    ["confidence"],
                    "Review ambiguous intent and encoding decisions before "
                    "downstream use",
                )
            )
        return self._result()


DEFAULT_RULE_TYPES: tuple[type[ValidationRule], ...] = (
    EmptyVisualizationRule,
    ChartCompatibilityRule,
    MissingAxisEncodingsRule,
    DimensionMeasureCompatibilityRule,
    DuplicateEncodingRule,
    InvalidAggregationRule,
    AggregationCompatibilityRule,
    ScatterRequirementsRule,
    HistogramRequirementsRule,
    PieRequirementsRule,
    StackedBarGroupingRule,
    TrendOrderedXAxisRule,
    UnsupportedEncodingCombinationRule,
    ConfidenceSanityRule,
)
