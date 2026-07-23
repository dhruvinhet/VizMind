"""Public symbolic PlanningEngine orchestration."""

from dataclasses import dataclass

from app.models.intent import IntentTensor
from app.planning.actions import ActionGenerator
from app.planning.exceptions import PlanningSearchError
from app.planning.heuristics import HeuristicScorer
from app.planning.plan import ChartType, PlannerMetadata, VisualizationPlan
from app.planning.rules import SymbolicRuleSet
from app.planning.search import BeamSearch
from app.planning.state import PlanningState
from app.planning.trace import SearchTrace


@dataclass(frozen=True, slots=True)
class PlanningConfig:
    """Explicit deterministic search limits for the PlanningEngine."""

    beam_width: int = 4
    maximum_search_depth: int = 7

    def __post_init__(self) -> None:
        """Validate planning limits when configuration is created."""
        if self.beam_width < 1:
            raise ValueError("beam_width must be at least 1")
        if self.maximum_search_depth < 1:
            raise ValueError("maximum_search_depth must be at least 1")


class PlanningEngine:
    """Convert IntentTensor objects into deterministic VisualizationPlans."""

    def __init__(self, config: PlanningConfig | None = None) -> None:
        """Initialize symbolic rules, actions, scoring, and beam search."""
        self._config = config or PlanningConfig()
        self._rules = SymbolicRuleSet()
        self._scorer = HeuristicScorer(self._rules)
        self._search = BeamSearch(
            action_generator=ActionGenerator(self._rules),
            scorer=self._scorer,
            beam_width=self._config.beam_width,
            maximum_depth=self._config.maximum_search_depth,
        )

    def plan(self, intent: IntentTensor) -> tuple[VisualizationPlan, SearchTrace]:
        """Search symbolic decisions and return the best plan with its trace."""
        result = self._search.run(PlanningState.initial(intent))
        state = result.best_state
        if state.selected_chart is None:
            raise PlanningSearchError("Selected planning state has no chart")

        plan = VisualizationPlan(
            task=intent.task,
            recommended_chart=state.selected_chart,
            x_encoding=state.x_encoding,
            y_encoding=state.y_encoding,
            color_encoding=state.color_encoding,
            size_encoding=state.size_encoding,
            facet_encoding=state.facet_encoding,
            aggregation_plan=list(state.aggregation_plan),
            sorting=list(state.sorting),
            filters=list(state.filters),
            warnings=self._warnings_for(state),
            confidence=self._confidence_for(state),
            planner_metadata=PlannerMetadata(
                selected_state_id=state.state_id,
                heuristic_score=state.score,
                explored_states=len(result.trace.entries),
                beam_width=self._config.beam_width,
                search_depth=state.depth,
            ),
        )
        return plan, result.trace

    @staticmethod
    def _confidence_for(state: PlanningState) -> float:
        heuristic_component = max(0.0, min(1.0, (state.score + 5.0) / 20.0))
        confidence = (state.intent.confidence * 0.75) + (heuristic_component * 0.25)
        if state.intent.ambiguity_detected:
            confidence -= 0.1
        return round(max(0.0, min(1.0, confidence)), 4)

    @staticmethod
    def _warnings_for(state: PlanningState) -> list[str]:
        warnings: list[str] = []
        if state.intent.ambiguity_detected:
            warnings.append("Input intent contains unresolved ambiguity")
        if not state.intent.measures:
            warnings.append("No measure was identified in the input intent")
        if state.selected_chart is ChartType.SCATTER and len(state.intent.measures) < 2:
            warnings.append("Scatter plans require two measures for complete encoding")
        if (
            state.selected_chart
            in {
                ChartType.BAR,
                ChartType.HORIZONTAL_BAR,
                ChartType.LINE,
                ChartType.STACKED_BAR,
                ChartType.PIE,
            }
            and not state.intent.dimensions
        ):
            warnings.append("Selected chart has no identified dimension")
        return warnings
