"""Strongly typed symbolic explanation models."""

from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.planning.plan import ChartType, EncodingRole
from app.planning.trace import EncodingChannel

NonEmptyString = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class DecisionCategory(StrEnum):
    """Chronological categories used by explanation decision steps."""

    INTENT = "intent"
    SEARCH = "search"
    CHART = "chart"
    ENCODING = "encoding"
    AGGREGATION = "aggregation"
    SORTING = "sorting"
    FILTERING = "filtering"
    VALIDATION = "validation"


class DecisionStep(BaseModel):
    """One chronological symbolic decision backed by explicit evidence."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    sequence: int = Field(ge=1)
    category: DecisionCategory
    statement: NonEmptyString
    evidence: list[NonEmptyString] = Field(default_factory=list)
    state_id: str | None = None


class EncodingReason(BaseModel):
    """Explanation for one selected encoding channel."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    channel: EncodingChannel
    field: NonEmptyString
    role: EncodingRole
    reason: NonEmptyString
    evidence_state_id: str | None = None


class CandidateEvaluation(BaseModel):
    """Best observed evidence for one explored chart candidate."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    chart: ChartType
    best_score: float
    states_explored: int = Field(ge=1)
    selected: bool
    outcome_reason: NonEmptyString


class HeuristicSummary(BaseModel):
    """Structured summary of deterministic planner search evidence."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    winning_score: float
    states_explored: int = Field(ge=0)
    candidate_charts: list[CandidateEvaluation] = Field(default_factory=list)
    winning_reason: NonEmptyString


class ValidationExplanation(BaseModel):
    """Read-only summary derived from an existing ValidationReport."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    is_valid: bool
    overall_score: float = Field(ge=0.0, le=100.0)
    errors: list[NonEmptyString] = Field(default_factory=list)
    warnings: list[NonEmptyString] = Field(default_factory=list)
    recommendations: list[NonEmptyString] = Field(default_factory=list)
    rules_executed: int = Field(ge=0)
    rules_passed: int = Field(ge=0)
    rules_failed: int = Field(ge=0)


class ExplanationMetadata(BaseModel):
    """Deterministic provenance and input-consistency metadata."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_version: Literal["1.0"] = "1.0"
    winning_state_id: str | None
    trace_entries: int = Field(ge=0)
    decision_step_count: int = Field(ge=1)
    validation_rule_count: int = Field(ge=0)
    inputs_consistent: bool
    consistency_notes: list[NonEmptyString] = Field(default_factory=list)


class Explanation(BaseModel):
    """Complete structured explanation derived from symbolic system evidence."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    summary: NonEmptyString
    decision_steps: list[DecisionStep]
    selected_chart_reason: NonEmptyString
    encoding_reasons: list[EncodingReason] = Field(default_factory=list)
    heuristic_summary: HeuristicSummary
    validation_summary: ValidationExplanation
    warnings: list[NonEmptyString] = Field(default_factory=list)
    recommendations: list[NonEmptyString] = Field(default_factory=list)
    metadata: ExplanationMetadata
