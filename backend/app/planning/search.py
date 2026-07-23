"""Deterministic beam search over symbolic planning actions."""

from dataclasses import dataclass

from app.planning.actions import ActionGenerator
from app.planning.exceptions import PlanningSearchError
from app.planning.heuristics import HeuristicScorer
from app.planning.state import PlanningState
from app.planning.trace import SearchTrace


@dataclass(frozen=True, slots=True)
class SearchResult:
    """Selected complete state and its complete exploration trace."""

    best_state: PlanningState
    trace: SearchTrace


class BeamSearch:
    """Explore planning states with deterministic beam pruning."""

    def __init__(
        self,
        action_generator: ActionGenerator,
        scorer: HeuristicScorer,
        beam_width: int,
        maximum_depth: int,
    ) -> None:
        """Initialize beam search with explicit limits and collaborators."""
        if beam_width < 1:
            raise ValueError("beam_width must be at least 1")
        if maximum_depth < 1:
            raise ValueError("maximum_depth must be at least 1")
        self._action_generator = action_generator
        self._scorer = scorer
        self._beam_width = beam_width
        self._maximum_depth = maximum_depth

    def run(self, initial_state: PlanningState) -> SearchResult:
        """Explore and return the highest-scoring complete planning state."""
        trace = SearchTrace(
            beam_width=self._beam_width,
            maximum_depth=self._maximum_depth,
        )
        trace.record(initial_state)
        beam: tuple[PlanningState, ...] = (initial_state,)

        for _ in range(self._maximum_depth):
            if all(state.is_complete for state in beam):
                break

            expanded: list[PlanningState] = []
            for state in sorted(beam, key=self._stable_state_key):
                for action in self._action_generator.actions_for(state):
                    child = action.apply(state)
                    evaluation = self._scorer.evaluate(child)
                    scored_child = child.with_score(evaluation.score)
                    trace.record(
                        scored_child,
                        reason=f"{child.reason}; {evaluation.reason}",
                    )
                    expanded.append(scored_child)

            if not expanded:
                break
            beam = tuple(
                sorted(expanded, key=self._ranked_state_key)[: self._beam_width]
            )

        complete_states = tuple(state for state in beam if state.is_complete)
        if not complete_states:
            raise PlanningSearchError(
                "Beam search reached its limit without a complete planning state"
            )

        best_state = sorted(complete_states, key=self._ranked_state_key)[0]
        trace.select(best_state.state_id)
        return SearchResult(best_state=best_state, trace=trace)

    @staticmethod
    def _stable_state_key(state: PlanningState) -> tuple[str, ...]:
        return (
            state.selected_chart.value if state.selected_chart else "",
            state.x_encoding.field if state.x_encoding else "",
            state.y_encoding.field if state.y_encoding else "",
            state.color_encoding.field if state.color_encoding else "",
            *state.history,
            state.state_id,
        )

    @classmethod
    def _ranked_state_key(
        cls,
        state: PlanningState,
    ) -> tuple[float, tuple[str, ...]]:
        return (-state.score, cls._stable_state_key(state))
