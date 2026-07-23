"""Ordered registry for independently executable validation rules."""

from app.constraints.exceptions import RuleRegistryError
from app.constraints.models import RuleResult
from app.constraints.rules import DEFAULT_RULE_TYPES, ValidationRule
from app.planning.plan import VisualizationPlan


class RuleRegistry:
    """Register and execute validation rules without a hardcoded call chain."""

    def __init__(self) -> None:
        """Initialize an empty rule registry."""
        self._rules: dict[str, ValidationRule] = {}

    def register(self, rule: ValidationRule) -> None:
        """Register one rule by its stable identifier."""
        if rule.rule_id in self._rules:
            raise RuleRegistryError(f"Rule '{rule.rule_id}' is already registered")
        self._rules[rule.rule_id] = rule

    def execute(self, plan: VisualizationPlan) -> tuple[RuleResult, ...]:
        """Execute every rule in deterministic priority and identifier order."""
        return tuple(rule.evaluate(plan) for rule in self.registered_rules)

    @property
    def registered_rules(self) -> tuple[ValidationRule, ...]:
        """Return all rules in deterministic execution order."""
        return tuple(
            sorted(
                self._rules.values(),
                key=lambda rule: (rule.priority, rule.rule_id),
            )
        )


def build_rule_registry() -> RuleRegistry:
    """Build the default registry with every Sprint 4 validation rule."""
    registry = RuleRegistry()
    for rule_type in DEFAULT_RULE_TYPES:
        registry.register(rule_type())
    return registry
