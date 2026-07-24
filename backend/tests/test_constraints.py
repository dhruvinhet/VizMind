"""Synthetic tests for the deterministic symbolic constraint engine."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from app.constraints import ConstraintValidator
from app.constraints.exceptions import RuleRegistryError
from app.constraints.models import IssueSeverity, ValidationIssue
from app.constraints.registry import RuleRegistry
from app.constraints.report import ValidationMetadata, ValidationReport
from app.constraints.rules import (
    AggregationCompatibilityRule,
    ChartCompatibilityRule,
    ConfidenceSanityRule,
    DimensionMeasureCompatibilityRule,
    DuplicateEncodingRule,
    EmptyVisualizationRule,
    HistogramRequirementsRule,
    InvalidAggregationRule,
    MissingAxisEncodingsRule,
    PieRequirementsRule,
    ScatterRequirementsRule,
    StackedBarGroupingRule,
    TrendOrderedXAxisRule,
    UnsupportedEncodingCombinationRule,
    ValidationRule,
)
from app.data.analyzer import DatasetAnalyzer
from app.models.intent import AggregationIntent
from app.planning.plan import (
    ChartType,
    EncodingRole,
    EncodingSpec,
    PlannerMetadata,
    VisualizationPlan,
)


def _metadata() -> PlannerMetadata:
    return PlannerMetadata(
        selected_state_id="selected-state",
        heuristic_score=10.0,
        explored_states=20,
        beam_width=4,
        search_depth=7,
    )


def _valid_bar_plan(confidence: float = 0.9) -> VisualizationPlan:
    return VisualizationPlan(
        task="comparison",
        recommended_chart=ChartType.BAR,
        x_encoding=EncodingSpec(field="region", role=EncodingRole.DIMENSION),
        y_encoding=EncodingSpec(
            field="sales",
            role=EncodingRole.MEASURE,
            aggregation="sum",
        ),
        aggregation_plan=[AggregationIntent(measure="sales", function="sum")],
        confidence=confidence,
        planner_metadata=_metadata(),
    )


def _rule_cases() -> tuple[tuple[ValidationRule, VisualizationPlan], ...]:
    base = _valid_bar_plan()
    return (
        (
            EmptyVisualizationRule(),
            base.model_copy(
                update={
                    "recommended_chart": ChartType.TABLE,
                    "x_encoding": None,
                    "y_encoding": None,
                    "aggregation_plan": [],
                }
            ),
        ),
        (
            ChartCompatibilityRule(),
            base.model_copy(update={"recommended_chart": ChartType.PIE}),
        ),
        (
            MissingAxisEncodingsRule(),
            base.model_copy(update={"y_encoding": None}),
        ),
        (
            DimensionMeasureCompatibilityRule(),
            base.model_copy(
                update={
                    "x_encoding": EncodingSpec(
                        field="profit",
                        role=EncodingRole.MEASURE,
                    )
                }
            ),
        ),
        (
            DuplicateEncodingRule(),
            base.model_copy(
                update={
                    "y_encoding": EncodingSpec(
                        field="region",
                        role=EncodingRole.MEASURE,
                        aggregation="sum",
                    )
                }
            ),
        ),
        (
            InvalidAggregationRule(),
            base.model_copy(
                update={
                    "x_encoding": EncodingSpec(
                        field="region",
                        role=EncodingRole.DIMENSION,
                        aggregation="sum",
                    )
                }
            ),
        ),
        (
            AggregationCompatibilityRule(),
            base.model_copy(
                update={
                    "aggregation_plan": [
                        AggregationIntent(measure="profit", function="sum")
                    ]
                }
            ),
        ),
        (
            ScatterRequirementsRule(),
            base.model_copy(
                update={
                    "task": "correlation",
                    "recommended_chart": ChartType.SCATTER,
                    "x_encoding": EncodingSpec(
                        field="region",
                        role=EncodingRole.DIMENSION,
                    ),
                }
            ),
        ),
        (
            HistogramRequirementsRule(),
            base.model_copy(
                update={
                    "task": "distribution",
                    "recommended_chart": ChartType.HISTOGRAM,
                    "x_encoding": EncodingSpec(
                        field="sales",
                        role=EncodingRole.MEASURE,
                    ),
                    "y_encoding": EncodingSpec(
                        field="profit",
                        role=EncodingRole.MEASURE,
                    ),
                }
            ),
        ),
        (
            PieRequirementsRule(),
            base.model_copy(
                update={
                    "task": "composition",
                    "recommended_chart": ChartType.PIE,
                    "color_encoding": EncodingSpec(
                        field="category",
                        role=EncodingRole.DIMENSION,
                    ),
                }
            ),
        ),
        (
            StackedBarGroupingRule(),
            base.model_copy(
                update={
                    "task": "composition",
                    "recommended_chart": ChartType.STACKED_BAR,
                }
            ),
        ),
        (
            TrendOrderedXAxisRule(),
            base.model_copy(
                update={
                    "task": "trend",
                    "recommended_chart": ChartType.LINE,
                    "x_encoding": EncodingSpec(
                        field="sales",
                        role=EncodingRole.MEASURE,
                    ),
                }
            ),
        ),
        (
            UnsupportedEncodingCombinationRule(),
            base.model_copy(
                update={
                    "task": "distribution",
                    "recommended_chart": ChartType.HISTOGRAM,
                    "x_encoding": EncodingSpec(
                        field="sales",
                        role=EncodingRole.MEASURE,
                    ),
                    "y_encoding": None,
                    "color_encoding": EncodingSpec(
                        field="region",
                        role=EncodingRole.DIMENSION,
                    ),
                }
            ),
        ),
        (ConfidenceSanityRule(), _valid_bar_plan(confidence=0.2)),
    )


def test_validation_report_rejects_inconsistent_validity() -> None:
    """ValidationReport enforces consistency between errors and is_valid."""
    issue = ValidationIssue(
        rule_id="test",
        severity=IssueSeverity.ERROR,
        message="Synthetic error",
        affected_fields=["x_encoding"],
        suggested_fix="Assign an x encoding",
    )

    with pytest.raises(ValidationError, match="is_valid"):
        ValidationReport(
            is_valid=True,
            overall_score=85,
            errors=[issue],
            validation_metadata=ValidationMetadata(
                rules_executed=0,
                rules_passed=0,
                rules_failed=0,
                total_issues=1,
            ),
        )


def test_rule_registry_orders_executes_and_rejects_duplicates() -> None:
    """Registry execution uses priority order and stable unique identifiers."""
    registry = RuleRegistry()
    registry.register(ConfidenceSanityRule())
    registry.register(EmptyVisualizationRule())

    results = registry.execute(_valid_bar_plan())

    assert [result.rule_id for result in results] == [
        "empty_visualization",
        "confidence_sanity",
    ]
    with pytest.raises(RuleRegistryError, match="already registered"):
        registry.register(EmptyVisualizationRule())


@pytest.mark.parametrize(
    ("rule", "plan"),
    _rule_cases(),
    ids=lambda value: value.rule_id if isinstance(value, ValidationRule) else None,
)
def test_each_validation_rule_detects_its_violation(
    rule: ValidationRule,
    plan: VisualizationPlan,
) -> None:
    """Every required rule independently emits its own structured issue."""
    result = rule.evaluate(plan)

    assert result.rule_id == rule.rule_id
    assert result.passed is False
    assert result.issues
    assert all(issue.rule_id == rule.rule_id for issue in result.issues)
    assert all(issue.affected_fields for issue in result.issues)
    assert all(issue.suggested_fix for issue in result.issues)


def test_valid_plan_produces_perfect_report() -> None:
    """A compatible complete plan passes every registered constraint."""
    report = ConstraintValidator().validate(_valid_bar_plan())

    assert report.is_valid is True
    assert report.overall_score == 100.0
    assert report.errors == []
    assert report.warnings == []
    assert report.recommendations == []
    assert report.validation_metadata.rules_executed == 14
    assert report.validation_metadata.rules_passed == 14


def test_validation_score_uses_deterministic_severity_penalties() -> None:
    """A recommendation subtracts exactly two points on repeated runs."""
    validator = ConstraintValidator()
    plan = _valid_bar_plan(confidence=0.2)

    first = validator.validate(plan)
    second = validator.validate(plan)

    assert first == second
    assert first.is_valid is True
    assert first.overall_score == 98.0
    assert len(first.recommendations) == 1


def test_end_to_end_invalid_plan_collects_multiple_rule_failures() -> None:
    """End-to-end validation aggregates independent scatter and duplicate errors."""
    measure = EncodingSpec(field="sales", role=EncodingRole.MEASURE)
    plan = _valid_bar_plan().model_copy(
        update={
            "task": "correlation",
            "recommended_chart": ChartType.SCATTER,
            "x_encoding": measure,
            "y_encoding": measure,
            "aggregation_plan": [],
        }
    )

    report = ConstraintValidator().validate(plan)
    failed_rule_ids = {
        result.rule_id for result in report.rule_results if not result.passed
    }

    assert report.is_valid is False
    assert report.overall_score == 70.0
    assert failed_rule_ids == {"duplicate_encodings", "scatter_requirements"}
    assert len(report.errors) == 2


def test_validation_never_mutates_visualization_plan() -> None:
    """ConstraintValidator leaves its input plan byte-for-byte equivalent."""
    plan = _valid_bar_plan()
    before = plan.model_dump(mode="json")

    ConstraintValidator().validate(plan)

    assert plan.model_dump(mode="json") == before


def test_dataset_grounding_rejects_unknown_and_wrong_type_fields(
    tmp_path: Path,
) -> None:
    """Dataset-aware validation checks truth, not only plan consistency."""
    source = tmp_path / "sales.csv"
    source.write_text("region,sales\nEMEA,120\nAPAC,90\n", encoding="utf-8")
    dataset = DatasetAnalyzer().analyze(source)
    plan = _valid_bar_plan().model_copy(
        update={
            "x_encoding": EncodingSpec(
                field="missing_region",
                role=EncodingRole.DIMENSION,
            ),
            "y_encoding": EncodingSpec(
                field="region",
                role=EncodingRole.MEASURE,
                aggregation="sum",
            ),
            "aggregation_plan": [AggregationIntent(measure="region", function="sum")],
        }
    )

    report = ConstraintValidator().validate(plan, dataset)

    assert report.is_valid is False
    assert report.validation_metadata.rules_executed == 15
    issue_ids = {issue.rule_id for issue in report.errors}
    assert "dataset_grounding.unknown_dataset_field" in issue_ids
    assert "dataset_grounding.measure_type_mismatch" in issue_ids
    assert "dataset_grounding.aggregation_type_mismatch" in issue_ids
