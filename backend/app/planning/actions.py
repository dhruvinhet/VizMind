"""Symbolic actions and deterministic action generation."""

from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.models.intent import AggregationIntent, FilterIntent, IntentTensor, SortIntent
from app.planning.plan import ChartType, EncodingRole, EncodingSpec
from app.planning.rules import SymbolicRuleSet
from app.planning.state import PlanningDecision, PlanningState


class PlanningAction(ABC):
    """A deterministic symbolic transformation of a PlanningState."""

    @property
    @abstractmethod
    def key(self) -> str:
        """Return the stable identity used for ordering and state IDs."""

    @property
    @abstractmethod
    def reason(self) -> str:
        """Return the explicit symbolic reason for this action."""

    @abstractmethod
    def apply(self, state: PlanningState) -> PlanningState:
        """Apply the action and return a new immutable state."""


@dataclass(frozen=True, slots=True)
class SelectChartAction(PlanningAction):
    """Select a symbolic chart family."""

    chart: ChartType
    rule_reason: str

    @property
    def key(self) -> str:
        """Return the deterministic action identity."""
        return f"select_chart:{self.chart.value}"

    @property
    def reason(self) -> str:
        """Return the chart-selection reason."""
        return self.rule_reason

    def apply(self, state: PlanningState) -> PlanningState:
        """Select the chart in a child state."""
        return state.transition(
            action=self.key,
            reason=self.reason,
            selected_chart=self.chart,
        )


@dataclass(frozen=True, slots=True)
class AssignXAxisAction(PlanningAction):
    """Assign or intentionally omit the x-axis encoding."""

    encoding: EncodingSpec | None

    @property
    def key(self) -> str:
        """Return the deterministic action identity."""
        field = self.encoding.field if self.encoding is not None else "none"
        return f"assign_x:{field}"

    @property
    def reason(self) -> str:
        """Return the x-axis assignment reason."""
        if self.encoding is None:
            return "No x-axis encoding selected"
        return f"Assign {self.encoding.role.value} '{self.encoding.field}' to x-axis"

    def apply(self, state: PlanningState) -> PlanningState:
        """Apply the x-axis decision."""
        return state.transition(
            action=self.key,
            reason=self.reason,
            x_encoding=self.encoding,
        )


@dataclass(frozen=True, slots=True)
class AssignYAxisAction(PlanningAction):
    """Assign or intentionally omit the y-axis encoding."""

    encoding: EncodingSpec | None

    @property
    def key(self) -> str:
        """Return the deterministic action identity."""
        field = self.encoding.field if self.encoding is not None else "none"
        return f"assign_y:{field}"

    @property
    def reason(self) -> str:
        """Return the y-axis assignment reason."""
        if self.encoding is None:
            return "No y-axis encoding selected"
        return f"Assign {self.encoding.role.value} '{self.encoding.field}' to y-axis"

    def apply(self, state: PlanningState) -> PlanningState:
        """Apply the y-axis decision."""
        return state.transition(
            action=self.key,
            reason=self.reason,
            y_encoding=self.encoding,
        )


@dataclass(frozen=True, slots=True)
class AssignColorAction(PlanningAction):
    """Assign or intentionally omit a color encoding."""

    encoding: EncodingSpec | None

    @property
    def key(self) -> str:
        """Return the deterministic action identity."""
        field = self.encoding.field if self.encoding is not None else "none"
        return f"assign_color:{field}"

    @property
    def reason(self) -> str:
        """Return the color assignment reason."""
        if self.encoding is None:
            return "No color encoding selected"
        return f"Assign dimension '{self.encoding.field}' to color"

    def apply(self, state: PlanningState) -> PlanningState:
        """Apply the color decision."""
        return state.transition(
            action=self.key,
            reason=self.reason,
            color_encoding=self.encoding,
        )


@dataclass(frozen=True, slots=True)
class ApplyAggregationAction(PlanningAction):
    """Carry validated semantic aggregations into the plan state."""

    aggregations: tuple[AggregationIntent, ...]

    @property
    def key(self) -> str:
        """Return the deterministic action identity."""
        return "apply_aggregations:intent"

    @property
    def reason(self) -> str:
        """Return the aggregation reason."""
        return "Apply aggregations declared by IntentTensor"

    def apply(self, state: PlanningState) -> PlanningState:
        """Apply the aggregation decision."""
        return state.transition(
            action=self.key,
            reason=self.reason,
            aggregation_plan=self.aggregations,
        )


@dataclass(frozen=True, slots=True)
class ApplySortingAction(PlanningAction):
    """Carry validated semantic sorting into the plan state."""

    sorting: tuple[SortIntent, ...]

    @property
    def key(self) -> str:
        """Return the deterministic action identity."""
        return "apply_sorting:intent"

    @property
    def reason(self) -> str:
        """Return the sorting reason."""
        return "Apply sorting declared by IntentTensor"

    def apply(self, state: PlanningState) -> PlanningState:
        """Apply the sorting decision."""
        return state.transition(
            action=self.key,
            reason=self.reason,
            sorting=self.sorting,
        )


@dataclass(frozen=True, slots=True)
class ApplyFilterAction(PlanningAction):
    """Carry validated semantic filters into the plan state."""

    filters: tuple[FilterIntent, ...]

    @property
    def key(self) -> str:
        """Return the deterministic action identity."""
        return "apply_filters:intent"

    @property
    def reason(self) -> str:
        """Return the filter reason."""
        return "Apply filters declared by IntentTensor"

    def apply(self, state: PlanningState) -> PlanningState:
        """Apply the filter decision."""
        return state.transition(
            action=self.key,
            reason=self.reason,
            filters=self.filters,
        )


class ActionGenerator:
    """Generate all legal symbolic actions for the next state decision."""

    def __init__(self, rules: SymbolicRuleSet) -> None:
        """Initialize action generation with centralized symbolic rules."""
        self._rules = rules

    def actions_for(self, state: PlanningState) -> tuple[PlanningAction, ...]:
        """Return stable, key-sorted actions for a planning state."""
        decision = state.next_decision
        actions: tuple[PlanningAction, ...]

        if decision is PlanningDecision.CHART:
            actions = self._chart_actions(state.intent)
        elif decision is PlanningDecision.X_AXIS:
            actions = tuple(
                AssignXAxisAction(encoding)
                for encoding in (*self._field_encodings(state.intent), None)
            )
        elif decision is PlanningDecision.Y_AXIS:
            y_encodings = tuple(
                encoding
                for encoding in self._field_encodings(state.intent)
                if state.x_encoding is None
                or encoding.field != state.x_encoding.field
                or (
                    encoding.role is EncodingRole.MEASURE
                    and encoding.aggregation in {"count", "distinct_count"}
                    and state.x_encoding.role is EncodingRole.DIMENSION
                )
            )
            actions = tuple(
                AssignYAxisAction(encoding) for encoding in (*y_encodings, None)
            )
        elif decision is PlanningDecision.COLOR:
            assigned_dimension_fields = {
                encoding.field
                for encoding in (state.x_encoding, state.y_encoding)
                if encoding is not None and encoding.role is EncodingRole.DIMENSION
            }
            color_encodings = tuple(
                EncodingSpec(field=field, role=EncodingRole.DIMENSION)
                for field in self._unique_sorted(state.intent.dimensions)
                if field not in assigned_dimension_fields
            )
            actions = tuple(
                AssignColorAction(encoding) for encoding in (*color_encodings, None)
            )
        elif decision is PlanningDecision.AGGREGATION:
            actions = (ApplyAggregationAction(tuple(state.intent.aggregations)),)
        elif decision is PlanningDecision.SORTING:
            actions = (ApplySortingAction(tuple(state.intent.sorting)),)
        elif decision is PlanningDecision.FILTERS:
            actions = (ApplyFilterAction(tuple(state.intent.filters)),)
        else:
            actions = ()

        return tuple(sorted(actions, key=lambda action: action.key))

    def _chart_actions(self, intent: IntentTensor) -> tuple[PlanningAction, ...]:
        candidates = self._rules.candidates_for(
            intent.task,
            intent.chart_preferences,
        )
        return tuple(
            SelectChartAction(
                chart=chart,
                rule_reason=f"Symbolic task rule candidate for '{intent.task}'",
            )
            for chart in candidates
        )

    def _field_encodings(self, intent: IntentTensor) -> tuple[EncodingSpec, ...]:
        dimensions = tuple(
            EncodingSpec(field=field, role=EncodingRole.DIMENSION)
            for field in self._unique_sorted(intent.dimensions)
        )
        measures = tuple(
            EncodingSpec(
                field=field,
                role=EncodingRole.MEASURE,
                aggregation=self._aggregation_for(field, intent),
            )
            for field in self._unique_sorted(intent.measures)
        )
        return (*dimensions, *measures)

    @staticmethod
    def _aggregation_for(field: str, intent: IntentTensor) -> str | None:
        for aggregation in intent.aggregations:
            if aggregation.measure == field:
                return aggregation.function
        return None

    @staticmethod
    def _unique_sorted(values: list[str]) -> tuple[str, ...]:
        return tuple(sorted(set(values), key=lambda value: (value.casefold(), value)))
