"""Deterministic symbolic planning engine tests."""

from dataclasses import FrozenInstanceError

import pytest
from pydantic import ValidationError

from app.models.intent import (
    AggregationIntent,
    FilterIntent,
    IntentTensor,
    SortIntent,
)
from app.planning.actions import SelectChartAction
from app.planning.exceptions import PlanningSearchError
from app.planning.heuristics import HeuristicScorer
from app.planning.plan import ChartType, PlannerMetadata, VisualizationPlan
from app.planning.planner import PlanningConfig, PlanningEngine
from app.planning.rules import SymbolicRuleSet
from app.planning.state import PlanningDecision, PlanningState


def _comparison_intent() -> IntentTensor:
    return IntentTensor(
        original_query="Show total sales by region.",
        task="comparison",
        measures=["sales"],
        dimensions=["region"],
        filters=[FilterIntent(field="region", operator="eq", value="EMEA")],
        aggregations=[AggregationIntent(measure="sales", function="sum")],
        sorting=[SortIntent(field="sales", direction="descending")],
        confidence=0.9,
    )


def test_visualization_plan_validates_confidence() -> None:
    """VisualizationPlan rejects confidence outside the normalized range."""
    metadata = PlannerMetadata(
        selected_state_id="state",
        heuristic_score=1.0,
        explored_states=1,
        beam_width=1,
        search_depth=1,
    )

    with pytest.raises(ValidationError):
        VisualizationPlan(
            task="comparison",
            recommended_chart=ChartType.BAR,
            confidence=1.1,
            planner_metadata=metadata,
        )


def test_planning_state_transition_is_immutable_and_stable() -> None:
    """An action creates an immutable child with a reproducible state ID."""
    root = PlanningState.initial(_comparison_intent())
    action = SelectChartAction(ChartType.BAR, "comparison rule")

    child = action.apply(root)
    repeated_child = action.apply(root)

    assert root.selected_chart is None
    assert root.next_decision is PlanningDecision.CHART
    assert child.selected_chart is ChartType.BAR
    assert child.next_decision is PlanningDecision.X_AXIS
    assert child.parent_id == root.state_id
    assert child.state_id == repeated_child.state_id
    with pytest.raises(FrozenInstanceError):
        child.score = 99.0  # type: ignore[misc]


def test_symbolic_rules_select_expected_primary_chart() -> None:
    """Every required task maps to its centralized primary chart rule."""
    rules = SymbolicRuleSet()
    expected = {
        "comparison": ChartType.BAR,
        "trend": ChartType.LINE,
        "distribution": ChartType.HISTOGRAM,
        "correlation": ChartType.SCATTER,
        "ranking": ChartType.HORIZONTAL_BAR,
        "composition": ChartType.STACKED_BAR,
    }

    assert {task: rules.candidates_for(task)[0] for task in expected} == expected


def test_heuristic_prefers_task_compatible_chart() -> None:
    """A primary task rule scores above an otherwise equivalent mismatch."""
    intent = _comparison_intent()
    root = PlanningState.initial(intent)
    bar_state = SelectChartAction(ChartType.BAR, "rule").apply(root)
    line_state = SelectChartAction(ChartType.LINE, "mismatch").apply(root)
    scorer = HeuristicScorer(SymbolicRuleSet())

    assert scorer.evaluate(bar_state).score > scorer.evaluate(line_state).score


def test_beam_search_is_deterministic() -> None:
    """Repeated searches produce identical plans and complete trace ordering."""
    engine = PlanningEngine(PlanningConfig(beam_width=3, maximum_search_depth=7))

    first_plan, first_trace = engine.plan(_comparison_intent())
    second_plan, second_trace = engine.plan(_comparison_intent())

    assert first_plan == second_plan
    assert first_trace == second_trace


def test_planning_engine_builds_renderer_independent_plan() -> None:
    """Planning converts intent fields into the expected symbolic bar plan."""
    plan, _ = PlanningEngine().plan(_comparison_intent())

    assert plan.recommended_chart is ChartType.BAR
    assert plan.x_encoding is not None
    assert plan.x_encoding.field == "region"
    assert plan.y_encoding is not None
    assert plan.y_encoding.field == "sales"
    assert plan.y_encoding.aggregation == "sum"
    assert plan.aggregation_plan == [AggregationIntent(measure="sales", function="sum")]
    assert plan.filters == [FilterIntent(field="region", operator="eq", value="EMEA")]
    assert plan.sorting == [SortIntent(field="sales", direction="descending")]
    assert plan.size_encoding is None
    assert plan.facet_encoding is None


def test_search_trace_records_every_explored_state_and_selection() -> None:
    """Trace entries retain parent links, scores, actions, and selected state."""
    plan, trace = PlanningEngine().plan(_comparison_intent())
    state_ids = {entry.state_id for entry in trace.entries}

    assert trace.entries[0].state_id == "root"
    assert trace.entries[0].parent_id is None
    assert len(state_ids) == len(trace.entries)
    assert all(
        entry.parent_id is None or entry.parent_id in state_ids
        for entry in trace.entries
    )
    assert all(entry.action_applied for entry in trace.entries)
    assert all(entry.reason for entry in trace.entries)
    assert trace.selected_state_id == plan.planner_metadata.selected_state_id
    selected_entry = next(
        entry for entry in trace.entries if entry.state_id == trace.selected_state_id
    )
    assert selected_entry.heuristic_score == plan.planner_metadata.heuristic_score
    assert selected_entry.selected_chart is ChartType.BAR


def test_search_depth_limit_fails_without_partial_plan() -> None:
    """An insufficient depth raises rather than returning an incomplete plan."""
    engine = PlanningEngine(
        PlanningConfig(beam_width=2, maximum_search_depth=6),
    )

    with pytest.raises(PlanningSearchError, match="without a complete"):
        engine.plan(_comparison_intent())


def test_explicit_pie_preference_beats_incomplete_stacked_bar() -> None:
    intent = IntentTensor(
        original_query="Show yield share by crop type using a pie chart.",
        task="composition",
        measures=["yield"],
        dimensions=["crop_type"],
        aggregations=[AggregationIntent(measure="yield", function="sum")],
        chart_preferences=["pie"],
        confidence=1.0,
    )

    plan, _ = PlanningEngine().plan(intent)

    assert plan.recommended_chart is ChartType.PIE
    assert plan.x_encoding is not None
    assert plan.y_encoding is not None


def test_table_preference_retains_a_requested_field() -> None:
    intent = IntentTensor(
        original_query="Show farm id, region, and crop type in a table.",
        task="summary",
        dimensions=["farm_id", "region", "crop_type"],
        chart_preferences=["table"],
        confidence=1.0,
    )

    plan, _ = PlanningEngine().plan(intent)

    assert plan.recommended_chart is ChartType.TABLE
    assert plan.x_encoding is not None or plan.y_encoding is not None
