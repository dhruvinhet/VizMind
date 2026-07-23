"""IntentTensor JSON parser tests."""

import pytest

from app.services.exceptions import IntentParsingError
from app.services.intent_parser import IntentTensorParser


def test_parser_extracts_fenced_json_and_validates_tensor() -> None:
    """The parser extracts JSON and treats the caller query as authoritative."""
    response = """Model output:\n```json
    {
      "original_query": "incorrect model copy",
      "task": "comparison",
      "measures": ["sales"],
      "dimensions": ["region"],
      "confidence": 0.92
    }
    ```"""

    intent = IntentTensorParser().parse(
        response,
        original_query="Show total sales by region.",
    )

    assert intent.original_query == "Show total sales by region."
    assert intent.task == "comparison"
    assert intent.measures == ["sales"]
    assert intent.dimensions == ["region"]


def test_parser_rejects_malformed_json() -> None:
    """Malformed provider output raises an explicit parsing error."""
    with pytest.raises(IntentParsingError, match="valid JSON object"):
        IntentTensorParser().parse("not-json {broken", original_query="Show sales")


def test_parser_reports_intent_validation_errors() -> None:
    """Syntactically valid JSON must still satisfy the IntentTensor schema."""
    with pytest.raises(IntentParsingError, match="confidence"):
        IntentTensorParser().parse(
            '{"task":"summary","confidence":4}',
            original_query="Show sales",
        )
