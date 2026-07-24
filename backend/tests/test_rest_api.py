"""Sprint 9 versioned REST transport tests."""

import io
import logging
import zipfile
from collections.abc import Iterator
from dataclasses import dataclass, replace
from pathlib import Path
from types import MappingProxyType
from typing import Any, cast

import pyarrow as pa  # type: ignore[import-untyped]
import pyarrow.parquet as pq  # type: ignore[import-untyped]
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.dependencies import (
    ApiDependencies,
    TemporaryUploadStore,
    WorkflowAdmissionController,
    WorkflowContextStore,
    get_api_dependencies,
)
from app.api.exceptions import PayloadTooLargeError, TooManyRequestsError
from app.api.schemas import UploadRequest
from app.config.settings import Environment, Settings
from app.core.bootstrap import create_application
from app.orchestrator import WorkflowEngine
from app.persistence.storage import SQLiteStorage
from app.persistence.upload_store import UploadRepository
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


class UnhealthyProvider(MockProvider):
    async def health_check(self) -> bool:
        return False


@pytest.fixture
def api_harness() -> Iterator[ApiHarness]:
    """Create a REST client with an application-scoped mocked workflow engine."""
    application = create_application(
        Settings(
            environment=Environment.TESTING,
            version="0.9.0+test",
            _env_file=None,
        )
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
                    framework_version="0.9.0+test",
                )
            }
        ),
        uploads=TemporaryUploadStore(),
        workflows=WorkflowContextStore(),
        framework_version="0.9.0+test",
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
            "framework_version": "0.9.0+test",
            "available_renderers": ["vega_lite"],
            "registered_workflow_stages": [
                "dataset",
                "semantic",
                "planning",
                "validation",
                "explanation",
                "rendering",
            ],
            "dependencies": {"provider": True, "storage": True},
        },
        "errors": [],
        "metadata": {
            "request_id": "req-health-test",
            "framework_version": "0.9.0+test",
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
        "framework_version": "0.9.0+test",
    }
    assert response.json()["status"] == "success"
    assert response.json()["errors"] == []


def test_readiness_reports_dependency_failure(api_harness: ApiHarness) -> None:
    dependencies = replace(
        api_harness.dependencies,
        provider=UnhealthyProvider(SEMANTIC_RESPONSE),
    )
    api_harness.application.dependency_overrides[get_api_dependencies] = lambda: (
        dependencies
    )

    response = api_harness.client.get("/api/v2/ready")

    assert response.status_code == 503
    assert response.json()["data"]["status"] == "degraded"
    assert response.json()["data"]["dependencies"]["provider"] is False


def test_upload_is_temporary_validated_and_uses_unique_resource_ids(
    api_harness: ApiHarness,
) -> None:
    """Multipart CSV uploads return safe metadata and opaque resource IDs."""
    first = api_harness.client.post(
        "/api/v2/upload",
        files={"file": ("sales.csv", CSV_CONTENT, "text/csv")},
    )
    second = api_harness.client.post(
        "/api/v2/upload",
        files={"file": ("sales.csv", CSV_CONTENT, "text/csv")},
    )

    assert first.status_code == second.status_code == 201
    first_data = first.json()["data"]
    second_data = second.json()["data"]
    assert first_data["upload_id"] != second_data["upload_id"]
    assert first_data["checksum"] == second_data["checksum"]
    assert first_data["format"] == "csv"
    assert first_data["size_bytes"] == len(CSV_CONTENT)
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

    assert unsupported.status_code == 415
    assert unsupported.json()["errors"][0]["code"] == "unsupported_upload_type"
    assert missing.status_code == 404
    assert missing.json()["errors"][0]["code"] == "upload_not_found"


def test_upload_rejects_mime_mismatch_and_fake_xlsx(
    api_harness: ApiHarness,
) -> None:
    mismatched = api_harness.client.post(
        "/api/v2/upload",
        files={"file": ("sales.csv", CSV_CONTENT, "application/json")},
    )
    fake_xlsx = api_harness.client.post(
        "/api/v2/upload",
        files={
            "file": (
                "sales.xlsx",
                b"not an office archive",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )

    assert mismatched.status_code == 415
    assert mismatched.json()["errors"][0]["code"] == "upload_media_type_mismatch"
    assert fake_xlsx.status_code == 415
    assert fake_xlsx.json()["errors"][0]["code"] == "invalid_xlsx_signature"


def test_parquet_upload_executes_the_public_workflow(
    api_harness: ApiHarness,
) -> None:
    destination = pa.BufferOutputStream()
    pq.write_table(
        pa.table({"region": ["EMEA", "APAC"], "sales": [120, 90]}),
        destination,
    )
    upload = api_harness.client.post(
        "/api/v2/upload",
        files={
            "file": (
                "sales.parquet",
                destination.getvalue().to_pybytes(),
                "application/vnd.apache.parquet",
            )
        },
    )

    assert upload.status_code == 201
    payload = _execute(api_harness, upload.json()["data"]["upload_id"])
    workflow = payload["data"]["workflow"]
    assert workflow["status"] == "completed"
    assert workflow["dataset"]["source_type"] == "parquet"


def test_upload_store_rejects_byte_and_archive_expansion_limits() -> None:
    store = TemporaryUploadStore(
        max_bytes=100_000,
        max_xlsx_compression_ratio=2,
    )
    small_store = TemporaryUploadStore(max_bytes=4)
    try:
        with pytest.raises(PayloadTooLargeError):
            small_store.save(
                UploadRequest(filename="large.csv", content_type="text/csv"),
                b"12345",
            )

        archive_bytes = io.BytesIO()
        with zipfile.ZipFile(
            archive_bytes,
            mode="w",
            compression=zipfile.ZIP_DEFLATED,
        ) as archive:
            archive.writestr("[Content_Types].xml", "x" * 10_000)
            archive.writestr("xl/workbook.xml", "x" * 10_000)
        with pytest.raises(PayloadTooLargeError):
            store.save(
                UploadRequest(
                    filename="bomb.xlsx",
                    content_type=(
                        "application/vnd.openxmlformats-officedocument."
                        "spreadsheetml.sheet"
                    ),
                ),
                archive_bytes.getvalue(),
            )
    finally:
        small_store.close()
        store.close()


def test_upload_metadata_survives_repository_restart(tmp_path: Path) -> None:
    database = tmp_path / "persistence.sqlite3"
    upload_root = tmp_path / "uploads"
    first_storage = SQLiteStorage(database)
    first_store = TemporaryUploadStore(
        UploadRepository(first_storage),
        root=upload_root,
    )
    asset = first_store.save(
        UploadRequest(filename="sales.csv", content_type="text/csv"),
        CSV_CONTENT,
    )
    first_storage.close()

    second_storage = SQLiteStorage(database)
    second_store = TemporaryUploadStore(
        UploadRepository(second_storage),
        root=upload_root,
    )
    try:
        recovered = second_store.get(asset.upload_id)
        assert recovered.checksum == asset.checksum
        assert recovered.path == asset.path
    finally:
        second_storage.close()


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
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.json()["metadata"]["request_id"] == "client-request-123"


def test_workflow_admission_controller_rejects_overload() -> None:
    controller = WorkflowAdmissionController(capacity=1)

    with controller.slot():
        with pytest.raises(TooManyRequestsError) as error:
            with controller.slot():
                pytest.fail("Over-capacity workflow slot was admitted")

    assert error.value.status_code == 429
    assert error.value.error.code == "workflow_capacity_exceeded"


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
