"""Semantic understanding domain exceptions."""


class SemanticUnderstandingError(Exception):
    """Base error raised by the semantic understanding module."""


class IntentParsingError(SemanticUnderstandingError):
    """Raised when provider output cannot produce a valid IntentTensor."""
