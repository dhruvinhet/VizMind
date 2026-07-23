"""Structured renderer errors."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

NonEmptyString = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class RendererIssue(BaseModel):
    """One structured validation or mapping issue from a renderer adapter."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    code: NonEmptyString
    message: NonEmptyString
    affected_fields: list[NonEmptyString] = Field(default_factory=list)


class RendererError(Exception):
    """Base exception containing renderer-ready structured issues."""

    def __init__(self, issues: list[RendererIssue]) -> None:
        """Initialize the error from one or more structured issues."""
        if not issues:
            raise ValueError("RendererError requires at least one issue")
        self.issues = tuple(issues)
        super().__init__("; ".join(issue.message for issue in issues))


class RendererValidationError(RendererError):
    """Raised when a renderable specification is incomplete or incompatible."""


class UnsupportedChartError(RendererValidationError):
    """Raised when an adapter cannot map a requested chart family."""


class RendererRegistryError(RendererError):
    """Raised for invalid renderer registry operations."""
