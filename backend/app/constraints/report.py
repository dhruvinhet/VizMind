"""Strongly typed aggregate validation report."""

from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.constraints.models import IssueSeverity, RuleResult, ValidationIssue


class ValidationMetadata(BaseModel):
    """Deterministic execution counts for a validation run."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    rules_executed: int = Field(ge=0)
    rules_passed: int = Field(ge=0)
    rules_failed: int = Field(ge=0)
    total_issues: int = Field(ge=0)


class ValidationReport(BaseModel):
    """Complete structured result of validating one VisualizationPlan."""

    model_config = ConfigDict(extra="forbid")

    is_valid: bool
    overall_score: float = Field(ge=0.0, le=100.0)
    errors: list[ValidationIssue] = Field(default_factory=list)
    warnings: list[ValidationIssue] = Field(default_factory=list)
    recommendations: list[ValidationIssue] = Field(default_factory=list)
    rule_results: list[RuleResult] = Field(default_factory=list)
    validation_metadata: ValidationMetadata

    @model_validator(mode="after")
    def validate_consistency(self) -> Self:
        """Reject reports whose summary conflicts with structured issues."""
        categorized = (
            (self.errors, IssueSeverity.ERROR),
            (self.warnings, IssueSeverity.WARNING),
            (self.recommendations, IssueSeverity.RECOMMENDATION),
        )
        for issues, expected_severity in categorized:
            if any(issue.severity is not expected_severity for issue in issues):
                raise ValueError("Validation issue appears in the wrong category")
        if self.is_valid == bool(self.errors):
            raise ValueError("is_valid must be false exactly when errors exist")
        if self.validation_metadata.total_issues != sum(
            len(issues) for issues, _ in categorized
        ):
            raise ValueError("total_issues does not match categorized issues")
        return self
