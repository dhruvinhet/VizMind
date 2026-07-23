"""Sprint 9 versioned REST transport tests."""

import logging
from collections.abc import Iterator
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.dependencies import (
    ApiDependencies,
    TemporaryUploadStore,
    WorkflowContextStore,
    get_api_dependencies,
)
from app.config.settings import Environment, Settings
from app.core.bootstrap import create_application
from app.orchestrator import WorkflowEngine
from app.rendering.adapter import RendererName
from app.services.intent_parser import IntentTensorParser
from app.services.semantic_understanding import SemanticUnderstandingService
from tests.mock_provider import MockProvider

SEMANTIC_RESPONSE = """
{
  "task": "comparison",
  "measures": ["sales"],
  "dimensions": ["region"],
  "filters": [],
  "aggregations": [{"measure": "sales", "function": "sum"}],
  "sorting": [{"field": "sales", "direction": "descending"}],
  "chart_preferences": ["bar"],
  "confidence": 0.95,
  "ambiguity_detected": false,
  "reasoning": "Compare total sales across regions."
}
"""
CSV_CONTENT = b"region,sales\nEMEA,120\nAPAC,90\nAMER,110\n"


@dataclass(frozen=True, slots=True)
class ApiHarness:
    """Injected application, client, provider, and API dependency graph."""

    application: FastAPI
    client: TestClient
    provider: MockProvider
    dependencies: ApiDependencies


@pytest.fixture
def api_harness() -> Iterator[ApiHarness]:
    """Create a REST client with an application-scoped mocked workflow engine."""
    application = create_application(
        Settings(environment=Environment.TESTING, version="0.9.0-test")
    )
    provider = MockProvider(SEMANTIC_RESPONSE)
    semantic_service = SemanticUnderstandingService(
        provider=provider,
        parser=IntentTensorParser(),
        logger=logging.getLogger("vizmind.tests.api.semantic"),
    )
    dependencies = ApiDependencies(
        workflow_engines=MappingProxyType(
            {
                RendererName.VEGA_LITE: WorkflowEngine(
                    semantic_service,
                    framework_version="0.9.0-test",
                )
            }
        ),
        uploads=TemporaryUploadStore(),
        workflows=WorkflowContextStore(),
        framework_version="0.9.0-test",
        service_name="VizMind",
    )
    application.dependency_overrides[get_api_dependencies] = lambda: dependencies
    with TestClient(application) as client:
        yield ApiHarness(application, client, provider, dependencies)
    dependencies.close()


def _upload(harness: ApiHarness, filename: str = "sales.csv") -> str:
    response = harness.client.post(
        "/api/v2/upload",
        files={"file": (filename, CSV_CONTENT, "text/csv")},
        headers={"X-Request-ID": "req-upload-test"},
    )
    assert response.status_code == 201
    return str(response.json()["data"]["upload_id"])


def _execute(harness: ApiHarness, upload_id: str) -> dict[str, Any]:
    response = harness.client.post(
        "/api/v2/workflow",
        json={
            "upload_id": upload_id,
            "user_query": "Show total sales by region.",
            "renderer": {"renderer": "vega_lite"},
        },
        headers={"X-Request-ID": "req-workflow-test"},
    )
    assert response.status_code == 200
    return cast(dict[str, Any], response.json())


def test_v2_health_reports_framework_capabilities(api_harness: ApiHarness) -> None:
    """Health returns readiness, renderers, stages, and a common envelope."""
    response = api_harness.client.get(
        "/api/v2/health",
        headers={"X-Request-ID": "req-health-test"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "status": "success",
        "data": {
            "status": "healthy",
            "framework_version": "0.9.0-test",
            "available_renderers": ["vega_lite"],
            "registered_workflow_stages": [
                "dataset",
                "semantic",
                "planning",
                "validation",
                "explanation",
                "rendering",
            ],
        },
        "errors": [],
        "metadata": {
            "request_id": "req-health-test",
            "framework_version": "0.9.0-test",
            "workflow_id": None,
        },
    }


def test_version_endpoint_uses_common_envelope(api_harness: ApiHarness) -> None:
    """Version reports the API and injected framework versions."""
    response = api_harness.client.get("/api/v2/version")

    assert response.status_code == 200
    assert response.json()["data"] == {
        "service": "VizMind",
        "api_version": "v2",
        "framework_version": "0.9.0-test",
    }
    assert response.json()["status"] == "success"
    assert response.json()["errors"] == []


def test_upload_is_temporary_validated_and_deterministic(
    api_harness: ApiHarness,
) -> None:
    """Multipart CSV uploads return safe metadata and stable content IDs."""
    first = api_harness.client.post(
        "/api/v2/upload",
        files={"file": ("sales.csv", CSV_CONTENT, "text/csv")},
    )
    second = api_harness.client.post(
        "/api/v2/upload",
        files={"file": ("sales.csv", CSV_CONTENT, "text/csv")},
    )

    assert first.status_code == second.status_code == 201
    assert first.json()["data"] == second.json()["data"]
    assert first.json()["data"]["format"] == "csv"
    assert first.json()["data"]["size_bytes"] == len(CSV_CONTENT)
    assert "path" not in first.text


def test_workflow_endpoint_executes_injected_engine(api_harness: ApiHarness) -> None:
    """The router delegates one request to the injected WorkflowEngine."""
    payload = _execute(api_harness, _upload(api_harness))
    workflow = payload["data"]["workflow"]

    assert payload["status"] == "success"
    assert payload["errors"] == []
    assert workflow["status"] == "completed"
    assert workflow["visualization_plan"]["recommended_chart"] == "bar"
    assert workflow["validation_report"]["is_valid"] is True
    assert workflow["renderer_output"]["specification"]["mark"] == {"type": "bar"}
    assert "dataset_path" not in workflow
    assert "events" not in workflow
    assert api_harness.provider.call_count == 1


def test_query_alias_executes_the_same_workflow_contract(
    api_harness: ApiHarness,
) -> None:
    """POST query maps transport fields without duplicating workflow logic."""
    response = api_harness.client.post(
        "/api/v2/query",
        json={
            "upload_id": _upload(api_harness),
            "query": "Show total sales by region.",
        },
    )

    assert response.status_code == 200
    assert response.json()["data"]["workflow"]["status"] == "completed"
    assert api_harness.provider.call_count == 1


def test_workflow_artifact_retrieval_and_serialization(
    api_harness: ApiHarness,
) -> None:
    """Stored context and artifact routes return JSON-only deterministic data."""
    execution = _execute(api_harness, _upload(api_harness))
    workflow = execution["data"]["workflow"]
    workflow_id = workflow["workflow_id"]

    retrieved = api_harness.client.get(f"/api/v2/workflow/{workflow_id}")
    explanation = api_harness.client.get(f"/api/v2/explanation/{workflow_id}")
    validation = api_harness.client.get(f"/api/v2/validation/{workflow_id}")
    render = api_harness.client.get(f"/api/v2/render/{workflow_id}")

    assert retrieved.status_code == 200
    assert retrieved.json()["data"]["workflow"] == workflow
    assert explanation.json()["data"]["artifact"]["summary"]
    assert validation.json()["data"]["artifact"]["is_valid"] is True
    assert render.json()["data"]["artifact"]["renderer"] == "vega_lite"
    assert render.json()["data"]["artifact"]["specification"]["$schema"].endswith(
        "vega-lite/v5.json"
    )


def test_request_validation_errors_use_structured_422_envelope(
    api_harness: ApiHarness,
) -> None:
    """Pydantic failures never escape as raw framework validation payloads."""
    response = api_harness.client.post(
        "/api/v2/workflow",
        json={"upload_id": "invalid", "user_query": ""},
        headers={"X-Request-ID": "req-validation-test"},
    )

    payload = response.json()
    assert response.status_code == 422
    assert payload["status"] == "error"
    assert payload["data"] is None
    assert payload["errors"]
    assert {error["code"] for error in payload["errors"]} == {
        "request_validation_error"
    }
    assert payload["metadata"]["request_id"] == "req-validation-test"


def test_upload_and_workflow_transport_errors_are_structured(
    api_harness: ApiHarness,
) -> None:
    """Unsupported uploads and missing upload IDs produce safe 400/404 errors."""
    unsupported = api_harness.client.post(
        "/api/v2/upload",
        files={"file": ("data.txt", b"value", "text/plain")},
    )
    missing = api_harness.client.post(
        "/api/v2/workflow",
        json={
            "upload_id": "up_000000000000000000000000",
            "user_query": "Show sales.",
        },
    )

    assert unsupported.status_code == 400
    assert unsupported.json()["errors"][0]["code"] == "unsupported_upload_type"
    assert missing.status_code == 404
    assert missing.json()["errors"][0]["code"] == "upload_not_found"


def test_unknown_routes_return_structured_404(api_harness: ApiHarness) -> None:
    """Unknown paths use the same safe error envelope."""
    response = api_harness.client.get("/api/v2/not-a-route")

    assert response.status_code == 404
    assert response.json()["status"] == "error"
    assert response.json()["errors"] == [
        {
            "code": "route_not_found",
            "message": "Requested resource was not found",
            "field": None,
        }
    ]


def test_request_middleware_adds_request_id_and_execution_time(
    api_harness: ApiHarness,
) -> None:
    """Middleware accepts safe request IDs and reports execution duration."""
    response = api_harness.client.get(
        "/api/v2/health",
        headers={"X-Request-ID": "client-request-123"},
    )

    assert response.headers["X-Request-ID"] == "client-request-123"
    assert float(response.headers["X-Execution-Time-Ms"]) >= 0.0
    assert response.json()["metadata"]["request_id"] == "client-request-123"


def test_unhandled_exceptions_are_translated_without_tracebacks(
    api_harness: ApiHarness,
) -> None:
    """Unexpected dependency errors become safe structured 500 responses."""

    def fail_dependency() -> ApiDependencies:
        raise RuntimeError("private internal failure")

    api_harness.application.dependency_overrides[get_api_dependencies] = fail_dependency
    response = api_harness.client.get("/api/v2/health")

    assert response.status_code == 500
    assert response.json()["errors"][0]["code"] == "internal_server_error"
    assert "private internal failure" not in response.text
    assert "Traceback" not in response.text
