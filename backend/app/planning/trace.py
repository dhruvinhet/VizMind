"""Search trace models for later explanation consumption."""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from app.planning.plan import ChartType, EncodingSpec
from app.planning.state import PlanningState


class EncodingChannel(StrEnum):
    """Encoding channels recorded in a trace entry."""

    X = "x"
    Y = "y"
    COLOR = "color"
    SIZE = "size"
    FACET = "facet"


class SearchTraceEntry(BaseModel):
    """One explored planning state and the decision that produced it."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    state_id: str
    parent_id: str | None
    action_applied: str
    heuristic_score: float
    reason: str
    selected_chart: ChartType | None
    selected_encodings: dict[EncodingChannel, EncodingSpec]
    depth: int = Field(ge=0)


class SearchTrace(BaseModel):
    """Complete deterministic record of explored beam-search states."""

    model_config = ConfigDict(extra="forbid")

    entries: list[SearchTraceEntry] = Field(default_factory=list)
    selected_state_id: str | None = None
    beam_width: int = Field(ge=1)
    maximum_depth: int = Field(ge=1)

    def record(self, state: PlanningState, reason: str | None = None) -> None:
        """Append an explored state to the trace."""
        encodings = {
            channel: encoding
            for channel, encoding in (
                (EncodingChannel.X, state.x_encoding),
                (EncodingChannel.Y, state.y_encoding),
                (EncodingChannel.COLOR, state.color_encoding),
                (EncodingChannel.SIZE, state.size_encoding),
                (EncodingChannel.FACET, state.facet_encoding),
            )
            if encoding is not None
        }
        self.entries.append(
            SearchTraceEntry(
                state_id=state.state_id,
                parent_id=state.parent_id,
                action_applied=state.last_action,
                heuristic_score=state.score,
                reason=reason or state.reason,
                selected_chart=state.selected_chart,
                selected_encodings=encodings,
                depth=state.depth,
            )
        )

    def select(self, state_id: str) -> None:
        """Record the state selected as the final plan source."""
        self.selected_state_id = state_id
