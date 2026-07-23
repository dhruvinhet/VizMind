"""Synthetic tests for deterministic symbolic explanation generation."""

from app.constraints import ConstraintValidator
from app.constraints.report import ValidationReport
from app.explanations import (
    ExplanationEngine,
    ExplanationFormatter,
    FormatterMode,
)
from app.explanations.models import DecisionCategory
from app.explanations.templates import TemplateKey, TemplateManager
from app.models.intent import AggregationIntent, IntentTensor
from app.planning import PlanningEngine, SearchTrace, VisualizationPlan


def _inputs() -> tuple[
    IntentTensor,
    VisualizationPlan,
    SearchTrace,
    ValidationReport,
]:
    intent = IntentTensor(
        original_query="Show total sales by region.",
        task="comparison",
        measures=["sales"],
        dimensions=["region"],
        aggregations=[AggregationIntent(measure="sales", function="sum")],
        confidence=0.9,
        reasoning="The request compares an aggregated measure across a dimension.",
    )
    plan, trace = PlanningEngine().plan(intent)
    validation = ConstraintValidator().validate(plan)
    return intent, plan, trace, validation


def test_explanation_generation_uses_symbolic_evidence() -> None:
    """Explanation contains task, winner, encodings, alternatives, and scores."""
    intent, plan, trace, validation = _inputs()

    explanation = ExplanationEngine().explain(intent, plan, trace, validation)

    assert "comparison" in explanation.summary
    assert "bar" in explanation.selected_chart_reason
    assert "12.50" in explanation.selected_chart_reason
    encoding_fields = [
        (reason.channel.value, reason.field) for reason in explanation.encoding_reasons
    ]
    assert encoding_fields == [
        ("x", "region"),
        ("y", "sales"),
    ]
    rejected = [
        candidate
        for candidate in explanation.heuristic_summary.candidate_charts
        if not candidate.selected
    ]
    assert {candidate.chart.value for candidate in rejected} == {
        "horizontal_bar",
        "table",
    }
    assert all("below" in candidate.outcome_reason for candidate in rejected)


def test_empty_search_trace_is_reported_without_invented_evidence() -> None:
    """An empty trace produces explicit consistency warnings and safe fallbacks."""
    intent, plan, _, validation = _inputs()
    empty_trace = SearchTrace(beam_width=4, maximum_depth=7)

    explanation = ExplanationEngine().explain(
        intent,
        plan,
        empty_trace,
        validation,
    )

    assert explanation.metadata.inputs_consistent is False
    assert explanation.metadata.winning_state_id is None
    assert explanation.heuristic_summary.states_explored == 0
    assert explanation.heuristic_summary.candidate_charts == []
    assert "no matching selected state" in explanation.selected_chart_reason
    assert any("no explored states" in warning for warning in explanation.warnings)


def test_validation_summary_uses_existing_report() -> None:
    """Validation score, rule counts, and recommendations are copied from report."""
    intent, plan, trace, _ = _inputs()
    low_confidence_plan = plan.model_copy(update={"confidence": 0.2})
    report = ConstraintValidator().validate(low_confidence_plan)

    explanation = ExplanationEngine().explain(
        intent,
        low_confidence_plan,
        trace,
        report,
    )

    assert explanation.validation_summary.is_valid is True
    assert explanation.validation_summary.overall_score == 98.0
    assert explanation.validation_summary.rules_executed == 14
    assert explanation.validation_summary.rules_failed == 1
    assert explanation.recommendations == ["Plan confidence is low"]


def test_decision_steps_are_chronological() -> None:
    """Decision steps begin with intent/search/chart and end with validation."""
    intent, plan, trace, validation = _inputs()

    steps = ExplanationEngine().explain(intent, plan, trace, validation).decision_steps

    assert [step.sequence for step in steps] == list(range(1, len(steps) + 1))
    assert [step.category for step in steps[:3]] == [
        DecisionCategory.INTENT,
        DecisionCategory.SEARCH,
        DecisionCategory.CHART,
    ]
    assert steps[-1].category is DecisionCategory.VALIDATION
    assert steps[0].evidence == ["Original query: Show total sales by region."]
    assert "recorded rationale" in steps[0].statement


def test_formatter_variants_use_the_same_explanation_model() -> None:
    """Short, detailed, and developer modes expose increasing evidence detail."""
    intent, plan, trace, validation = _inputs()
    explanation = ExplanationEngine().explain(intent, plan, trace, validation)
    formatter = ExplanationFormatter()

    short = formatter.format(explanation, FormatterMode.SHORT)
    detailed = formatter.format(explanation, FormatterMode.DETAILED)
    developer = formatter.format(explanation, FormatterMode.DEVELOPER)

    assert short == explanation.summary
    assert explanation.summary in detailed
    assert "Decision steps:" in detailed
    assert "Candidate search evidence:" not in detailed
    assert "Candidate search evidence:" in developer
    assert explanation.metadata.winning_state_id is not None
    assert explanation.metadata.winning_state_id in developer
    assert len(short) < len(detailed) < len(developer)


def test_template_manager_renders_deterministically() -> None:
    """Reusable templates render the same evidence into stable text."""
    manager = TemplateManager()

    rendered = manager.render(
        TemplateKey.SUMMARY,
        task="comparison",
        chart="bar",
        validation_score=100.0,
    )

    assert rendered == (
        "The 'comparison' intent produced a 'bar' plan with validation score 100.00."
    )


def test_explanation_metadata_matches_source_models() -> None:
    """Metadata counts and selected state remain consistent with frozen inputs."""
    intent, plan, trace, validation = _inputs()

    explanation = ExplanationEngine().explain(intent, plan, trace, validation)

    assert explanation.metadata.inputs_consistent is True
    assert explanation.metadata.consistency_notes == []
    assert explanation.metadata.winning_state_id == trace.selected_state_id
    assert explanation.metadata.trace_entries == len(trace.entries)
    assert explanation.metadata.decision_step_count == len(explanation.decision_steps)
    assert explanation.metadata.validation_rule_count == len(validation.rule_results)


def test_explanation_output_is_deterministic() -> None:
    """Repeated generation and formatting produce identical structured output."""
    intent, plan, trace, validation = _inputs()
    engine = ExplanationEngine()
    formatter = ExplanationFormatter()

    first = engine.explain(intent, plan, trace, validation)
    second = engine.explain(intent, plan, trace, validation)

    assert first == second
    assert formatter.developer(first) == formatter.developer(second)


def test_explanation_engine_does_not_mutate_inputs() -> None:
    """Explanation generation leaves all four frozen-stage inputs unchanged."""
    intent, plan, trace, validation = _inputs()
    before = tuple(
        model.model_dump(mode="json") for model in (intent, plan, trace, validation)
    )

    ExplanationEngine().explain(intent, plan, trace, validation)

    after = tuple(
        model.model_dump(mode="json") for model in (intent, plan, trace, validation)
    )
    assert after == before
