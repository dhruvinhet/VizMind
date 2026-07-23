"""Typed validation issue and rule-result models."""

from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

NonEmptyString = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class IssueSeverity(StrEnum):
    """Severity levels used for validation issues and score penalties."""

    ERROR = "error"
    WARNING = "warning"
    RECOMMENDATION = "recommendation"


class ValidationIssue(BaseModel):
    """A structured issue emitted by one independently executed rule."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    rule_id: NonEmptyString
    severity: IssueSeverity
    message: NonEmptyString
    affected_fields: list[NonEmptyString] = Field(default_factory=list)
    suggested_fix: NonEmptyString


class RuleResult(BaseModel):
    """Deterministic outcome of one validation rule execution."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    rule_id: NonEmptyString
    passed: bool
    issues: list[ValidationIssue] = Field(default_factory=list)
    score_penalty: float = Field(default=0.0, ge=0.0)
