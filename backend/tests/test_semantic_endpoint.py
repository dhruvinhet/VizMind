"""Semantic endpoint tests using a mocked LLM provider."""

import logging
from typing import cast

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.dependencies.providers import get_semantic_service
from app.services.intent_parser import IntentTensorParser
from app.services.semantic_understanding import SemanticUnderstandingService
from tests.mock_provider import MockProvider


def _override_semantic_service(
    application: FastAPI,
    provider: MockProvider,
) -> None:
    service = SemanticUnderstandingService(
        provider=provider,
        parser=IntentTensorParser(),
        logger=logging.getLogger("vizmind.tests.semantic"),
    )
    application.dependency_overrides[get_semantic_service] = lambda: service


def test_semantic_endpoint_returns_validated_intent(client: TestClient) -> None:
    """The endpoint returns only a validated IntentTensor from a mock provider."""
    provider = MockProvider(
        """{
          "task": "comparison",
          "measures": ["sales"],
          "dimensions": ["region"],
          "aggregations": [{"measure": "sales", "function": "sum"}],
          "confidence": 0.96,
          "ambiguity_detected": false
        }"""
    )
    _override_semantic_service(cast(FastAPI, client.app), provider)

    response = client.post(
        "/api/v1/semantic/parse",
        json={"query": "Show total sales by region."},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["original_query"] == "Show total sales by region."
    assert payload["measures"] == ["sales"]
    assert payload["dimensions"] == ["region"]
    assert payload["aggregations"] == [
        {"measure": "sales", "function": "sum", "alias": None}
    ]
    assert provider.call_count == 1
    assert provider.last_prompt is not None
    assert "Return ONLY valid JSON" in provider.last_prompt


def test_semantic_endpoint_hides_malformed_provider_output(
    client: TestClient,
) -> None:
    """Malformed raw output is converted to a safe upstream error response."""
    provider = MockProvider("private malformed provider output")
    _override_semantic_service(cast(FastAPI, client.app), provider)

    response = client.post(
        "/api/v1/semantic/parse",
        json={"query": "Show sales"},
    )

    assert response.status_code == 502
    assert response.json() == {
        "detail": "Provider response could not be validated as an IntentTensor"
    }
    assert "private malformed" not in response.text
