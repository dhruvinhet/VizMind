"""Immutable planning search state."""

from dataclasses import dataclass, replace
from enum import StrEnum
from hashlib import sha256

from app.models.intent import AggregationIntent, FilterIntent, IntentTensor, SortIntent
from app.planning.plan import ChartType, EncodingSpec


class PlanningDecision(StrEnum):
    """Ordered symbolic decisions made during planning."""

    CHART = "chart"
    X_AXIS = "x_axis"
    Y_AXIS = "y_axis"
    COLOR = "color"
    AGGREGATION = "aggregation"
    SORTING = "sorting"
    FILTERS = "filters"


DECISION_ORDER = (
    PlanningDecision.CHART,
    PlanningDecision.X_AXIS,
    PlanningDecision.Y_AXIS,
    PlanningDecision.COLOR,
    PlanningDecision.AGGREGATION,
    PlanningDecision.SORTING,
    PlanningDecision.FILTERS,
)


@dataclass(frozen=True, slots=True)
class PlanningState:
    """Immutable snapshot of one symbolic planning path."""

    state_id: str
    parent_id: str | None
    intent: IntentTensor
    remaining_decisions: tuple[PlanningDecision, ...]
    selected_chart: ChartType | None = None
    x_encoding: EncodingSpec | None = None
    y_encoding: EncodingSpec | None = None
    color_encoding: EncodingSpec | None = None
    size_encoding: EncodingSpec | None = None
    facet_encoding: EncodingSpec | None = None
    aggregation_plan: tuple[AggregationIntent, ...] = ()
    sorting: tuple[SortIntent, ...] = ()
    filters: tuple[FilterIntent, ...] = ()
    score: float = 0.0
    history: tuple[str, ...] = ()
    last_action: str = "initialize"
    reason: str = "Initial planning state"
    depth: int = 0

    @classmethod
    def initial(cls, intent: IntentTensor) -> "PlanningState":
        """Create the deterministic root state for an IntentTensor."""
        return cls(
            state_id="root",
            parent_id=None,
            intent=intent,
            remaining_decisions=DECISION_ORDER,
        )

    @property
    def next_decision(self) -> PlanningDecision | None:
        """Return the next unresolved decision, if any."""
        if not self.remaining_decisions:
            return None
        return self.remaining_decisions[0]

    @property
    def is_complete(self) -> bool:
        """Return whether every configured decision has been resolved."""
        return not self.remaining_decisions

    def transition(
        self,
        *,
        action: str,
        reason: str,
        selected_chart: ChartType | None = None,
        x_encoding: EncodingSpec | None = None,
        y_encoding: EncodingSpec | None = None,
        color_encoding: EncodingSpec | None = None,
        aggregation_plan: tuple[AggregationIntent, ...] | None = None,
        sorting: tuple[SortIntent, ...] | None = None,
        filters: tuple[FilterIntent, ...] | None = None,
    ) -> "PlanningState":
        """Return a child state containing one additional symbolic decision."""
        identifier_source = f"{self.state_id}|{action}"
        state_id = sha256(identifier_source.encode("utf-8")).hexdigest()[:16]
        remaining = self.remaining_decisions[1:] if self.remaining_decisions else ()
        return PlanningState(
            state_id=state_id,
            parent_id=self.state_id,
            intent=self.intent,
            remaining_decisions=remaining,
            selected_chart=selected_chart or self.selected_chart,
            x_encoding=x_encoding or self.x_encoding,
            y_encoding=y_encoding or self.y_encoding,
            color_encoding=color_encoding or self.color_encoding,
            size_encoding=self.size_encoding,
            facet_encoding=self.facet_encoding,
            aggregation_plan=(
                aggregation_plan
                if aggregation_plan is not None
                else self.aggregation_plan
            ),
            sorting=sorting if sorting is not None else self.sorting,
            filters=filters if filters is not None else self.filters,
            score=self.score,
            history=(*self.history, action),
            last_action=action,
            reason=reason,
            depth=self.depth + 1,
        )

    def with_score(self, score: float) -> "PlanningState":
        """Return an identical state with its heuristic score replaced."""
        return replace(self, score=score)
