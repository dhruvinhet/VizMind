"""Deterministic heuristic scoring for symbolic planning states."""

from dataclasses import dataclass
from types import MappingProxyType

from app.planning.plan import ChartType, EncodingRole, EncodingSpec
from app.planning.rules import SymbolicRuleSet
from app.planning.state import PlanningDecision, PlanningState

ENCODING_EXPECTATIONS = MappingProxyType(
    {
        ChartType.BAR: (EncodingRole.DIMENSION, EncodingRole.MEASURE),
        ChartType.HORIZONTAL_BAR: (EncodingRole.MEASURE, EncodingRole.DIMENSION),
        ChartType.LINE: (EncodingRole.DIMENSION, EncodingRole.MEASURE),
        ChartType.HISTOGRAM: (EncodingRole.MEASURE, None),
        ChartType.SCATTER: (EncodingRole.MEASURE, EncodingRole.MEASURE),
        ChartType.STACKED_BAR: (EncodingRole.DIMENSION, EncodingRole.MEASURE),
        ChartType.PIE: (EncodingRole.DIMENSION, EncodingRole.MEASURE),
        ChartType.TABLE: (None, None),
    }
)


@dataclass(frozen=True, slots=True)
class HeuristicEvaluation:
    """Score and auditable reason produced by heuristic evaluation."""

    score: float
    reason: str


class HeuristicScorer:
    """Score planning states using explicit, deterministic criteria."""

    def __init__(self, rules: SymbolicRuleSet) -> None:
        """Initialize scoring with the centralized task rules."""
        self._rules = rules

    def evaluate(self, state: PlanningState) -> HeuristicEvaluation:
        """Return a deterministic compatibility and completeness score."""
        if state.selected_chart is None:
            return HeuristicEvaluation(0.0, "Chart decision is unresolved")

        chart = state.selected_chart
        score = 0.0
        reasons: list[str] = []

        rank = self._rules.compatibility_rank(state.intent.task, chart)
        if rank == 0:
            score += 5.0
            reasons.append("primary task rule")
        elif rank is not None:
            score += 3.0
            reasons.append("secondary task rule")
        elif chart is ChartType.TABLE:
            score += 0.5
            reasons.append("renderer-independent fallback")
        else:
            score -= 1.5
            reasons.append("task mismatch")

        if self._rules.is_explicit_preference(chart, state.intent.chart_preferences):
            score += 3.0
            reasons.append("explicit chart preference")

        score += self._data_compatibility_score(state, reasons)
        score += self._encoding_score(state, reasons)
        score += self._aggregation_score(state, reasons)

        if state.intent.ambiguity_detected:
            score -= 1.5
            reasons.append("ambiguity penalty")

        return HeuristicEvaluation(round(score, 6), ", ".join(reasons))

    @staticmethod
    def _data_compatibility_score(
        state: PlanningState,
        reasons: list[str],
    ) -> float:
        chart = state.selected_chart
        measure_count = len(state.intent.measures)
        dimension_count = len(state.intent.dimensions)
        score = 0.0

        required_measures = 2 if chart is ChartType.SCATTER else 1
        if chart is ChartType.TABLE:
            required_measures = 0

        if measure_count >= required_measures:
            score += 1.5
            reasons.append("measure-compatible")
        else:
            score -= 3.0
            reasons.append("insufficient measures")

        requires_dimension = chart in {
            ChartType.BAR,
            ChartType.HORIZONTAL_BAR,
            ChartType.LINE,
            ChartType.STACKED_BAR,
            ChartType.PIE,
        }
        if not requires_dimension or dimension_count > 0:
            score += 1.0
            reasons.append("dimension-compatible")
        else:
            score -= 2.0
            reasons.append("missing dimension")

        return score

    def _encoding_score(
        self,
        state: PlanningState,
        reasons: list[str],
    ) -> float:
        if state.selected_chart is None:
            return 0.0
        if state.selected_chart is ChartType.TABLE:
            if (
                PlanningDecision.X_AXIS in state.remaining_decisions
                or PlanningDecision.Y_AXIS in state.remaining_decisions
            ):
                return 0.0
            if state.x_encoding is not None or state.y_encoding is not None:
                reasons.append("table field retained")
                return 2.0
            reasons.append("empty table penalty")
            return -2.0
        expected_x, expected_y = ENCODING_EXPECTATIONS[state.selected_chart]
        score = 0.0

        if PlanningDecision.X_AXIS not in state.remaining_decisions:
            score += self._channel_score(state.x_encoding, expected_x)
        if PlanningDecision.Y_AXIS not in state.remaining_decisions:
            score += self._channel_score(state.y_encoding, expected_y)

        if PlanningDecision.COLOR not in state.remaining_decisions:
            if (
                state.selected_chart is ChartType.STACKED_BAR
                and state.color_encoding is not None
                and state.color_encoding.role is EncodingRole.DIMENSION
            ):
                score += 1.0
                reasons.append("composition color grouping")
            elif state.selected_chart is ChartType.STACKED_BAR:
                score -= 3.0
                reasons.append("missing composition color grouping")
            elif state.color_encoding is not None:
                score -= 0.25
                reasons.append("unnecessary color encoding")

        if (
            PlanningDecision.X_AXIS not in state.remaining_decisions
            and PlanningDecision.Y_AXIS not in state.remaining_decisions
        ):
            reasons.append("encoding completeness evaluated")
        return score

    @staticmethod
    def _channel_score(
        encoding: EncodingSpec | None,
        expected_role: EncodingRole | None,
    ) -> float:
        if expected_role is None:
            return 0.5 if encoding is None else -0.5
        if encoding is None:
            return -2.0
        return 2.0 if encoding.role is expected_role else -1.5

    @staticmethod
    def _aggregation_score(
        state: PlanningState,
        reasons: list[str],
    ) -> float:
        if PlanningDecision.AGGREGATION in state.remaining_decisions:
            return 0.0
        expected = tuple(state.intent.aggregations)
        if state.aggregation_plan == expected:
            reasons.append("aggregation-compatible")
            return 1.0 if expected else 0.25
        reasons.append("aggregation mismatch")
        return -1.5
