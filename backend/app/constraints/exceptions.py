"""Constraint engine exceptions."""


class ConstraintEngineError(Exception):
    """Base error raised by the symbolic constraint engine."""


class RuleRegistryError(ConstraintEngineError, ValueError):
    """Raised for invalid rule registry operations."""
