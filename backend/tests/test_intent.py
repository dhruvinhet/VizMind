"""IntentTensor model validation tests."""

import pytest
from pydantic import ValidationError

from app.models.intent import IntentTensor


def test_intent_tensor_applies_safe_defaults() -> None:
    """Optional collections and flags receive deterministic defaults."""
    intent = IntentTensor(original_query="Show sales", task="summary")

    assert intent.measures == []
    assert intent.filters == []
    assert intent.confidence == 0.0
    assert intent.ambiguity_detected is False
    assert intent.metadata == {}


def test_intent_tensor_rejects_out_of_range_confidence() -> None:
    """Confidence values outside the normalized range are rejected."""
    with pytest.raises(ValidationError):
        IntentTensor(
            original_query="Show sales",
            task="summary",
            confidence=1.1,
        )
