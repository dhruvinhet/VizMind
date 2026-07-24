"""Deterministic aggregate constraint validation service."""

from types import MappingProxyType

from app.constraints.dataset_validation import validate_plan_against_dataset
from app.constraints.models import IssueSeverity, RuleResult, ValidationIssue
from app.constraints.registry import RuleRegistry, build_rule_registry
from app.constraints.report import ValidationMetadata, ValidationReport
from app.data.dataset import Dataset
from app.planning.plan import VisualizationPlan

SEVERITY_PENALTIES = MappingProxyType(
    {
        IssueSeverity.ERROR: 15.0,
        IssueSeverity.WARNING: 5.0,
        IssueSeverity.RECOMMENDATION: 2.0,
    }
)


class ConstraintValidator:
    """Run registered rules and return a structured ValidationReport."""

    def __init__(self, registry: RuleRegistry | None = None) -> None:
        """Initialize with an explicit registry or the complete default set."""
        self._registry = registry or build_rule_registry()

    def validate(
        self,
        plan: VisualizationPlan,
        dataset: Dataset | None = None,
    ) -> ValidationReport:
        """Validate a plan without generating, repairing, or mutating it."""
        raw_results = list(self._registry.execute(plan))
        if dataset is not None:
            raw_results.append(validate_plan_against_dataset(plan, dataset))
        rule_results: list[RuleResult] = []
        all_issues: list[ValidationIssue] = []

        for result in raw_results:
            penalty = sum(SEVERITY_PENALTIES[issue.severity] for issue in result.issues)
            rule_results.append(result.model_copy(update={"score_penalty": penalty}))
            all_issues.extend(result.issues)

        errors = [
            issue for issue in all_issues if issue.severity is IssueSeverity.ERROR
        ]
        warnings = [
            issue for issue in all_issues if issue.severity is IssueSeverity.WARNING
        ]
        recommendations = [
            issue
            for issue in all_issues
            if issue.severity is IssueSeverity.RECOMMENDATION
        ]
        total_penalty = sum(result.score_penalty for result in rule_results)
        failed_rules = sum(not result.passed for result in rule_results)

        return ValidationReport(
            is_valid=not errors,
            overall_score=round(max(0.0, 100.0 - total_penalty), 4),
            errors=errors,
            warnings=warnings,
            recommendations=recommendations,
            rule_results=rule_results,
            validation_metadata=ValidationMetadata(
                rules_executed=len(rule_results),
                rules_passed=len(rule_results) - failed_rules,
                rules_failed=failed_rules,
                total_issues=len(all_issues),
            ),
        )
