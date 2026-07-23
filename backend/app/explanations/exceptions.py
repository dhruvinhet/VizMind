"""Explanation engine exceptions."""


class ExplanationError(Exception):
    """Base error raised by deterministic explanation components."""


class ExplanationTemplateError(ExplanationError, KeyError):
    """Raised when a requested explanation template is unavailable."""
