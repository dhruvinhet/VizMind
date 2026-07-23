"""Sprint 12 persistence, session, serialization, and retention tests."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import cast

import pytest
from pydantic import JsonValue, ValidationError

from app.connectors.models import PostgresConnection
from app.orchestrator.context import WorkflowContext
from app.orchestrator.models import (
    ExecutionMetadata,
    StageName,
    WorkflowErrorInfo,
    WorkflowStarted,
    WorkflowStatus,
)
from app.persistence import (
    ConnectorRepository,
    InMemoryStorage,
    RetentionManager,
    RetentionPolicy,
    SecretReference,
    SessionRepository,
    SQLiteStorage,
    UploadRepository,
    VersionedSerializer,
    WorkflowRepository,
)
from app.persistence.exceptions import (
    MigrationError,
    RecordAlreadyExistsError,
    RecordNotFoundError,
    SecretPersistenceError,
    UnsupportedSchemaVersionError,
)
from app.rendering.adapter import RendererName
from app.rendering.specification import RendererOutput


def _workflow(
    workflow_id: str,
    status: WorkflowStatus,
    occurred_at: datetime,
    *,
    include_event: bool = False,
) -> WorkflowContext:
    errors = (
        (
            WorkflowErrorInfo(
                code="render_failed",
                message="Rendering failed",
                stage=StageName.RENDERING,
                exception_type="RendererError",
                details=("safe-detail",),
            ),
        )
        if status is WorkflowStatus.FAILED
        else ()
    )
    output = RendererOutput(
        renderer="vega_lite",
        media_type="application/vnd.vegalite.v5+json",
        specification={"mark": {"type": "bar"}},
    )
    events = (
        (WorkflowStarted(workflow_id=workflow_id, occurred_at=occurred_at),)
        if include_event
        else ()
    )
    return WorkflowContext(
        workflow_id=workflow_id,
        dataset_path=Path("sales.csv"),
        user_query="Show sales by region",
        renderer_name=RendererName.VEGA_LITE,
        renderer_output=output,
        status=status,
        execution_metadata=ExecutionMetadata(
            workflow_id=workflow_id,
            started_at=occurred_at,
            completed_at=occurred_at if status is not WorkflowStatus.RUNNING else None,
            duration_ms=25.0 if status is not WorkflowStatus.RUNNING else None,
            completed_stages=(StageName.DATASET,),
            failed_stage=StageName.RENDERING
            if status is WorkflowStatus.FAILED
            else None,
            framework_version="0.12.0-test",
        ),
        errors=errors,
        events=events,
    )


def test_in_memory_storage_is_namespaced_and_deterministic() -> None:
    storage = InMemoryStorage()
    storage.put("items", "b", "second")
    storage.put("items", "a", "first")
    storage.put("other", "a", "other")

    assert tuple(entry.key for entry in storage.list("items")) == ("a", "b")
    assert storage.get("items", "a") is not None
    assert storage.delete("items", "missing") is False


def test_sqlite_storage_survives_reopen(tmp_path: Path) -> None:
    path = tmp_path / "persistence.sqlite3"
    first_storage = SQLiteStorage(path)
    first_sessions = SessionRepository(first_storage)
    created = datetime(2026, 1, 1, tzinfo=UTC)
    first_sessions.create("session-1", created_at=created)
    first_storage.close()

    second_storage = SQLiteStorage(path)
    restored = SessionRepository(second_storage).get("session-1")
    second_storage.close()

    assert restored.created_at == created
    assert restored.session_id == "session-1"


def test_workflow_repository_round_trips_artifacts_errors_and_metadata() -> None:
    storage = InMemoryStorage()
    repository = WorkflowRepository(storage)
    when = datetime(2026, 2, 1, tzinfo=UTC)
    context = _workflow("wf-failed", WorkflowStatus.FAILED, when, include_event=True)

    repository.save(context, saved_at=when)
    restored = repository.get("wf-failed")
    raw = storage.get("workflows", "wf-failed")

    assert restored.renderer_output == context.renderer_output
    assert restored.execution_metadata == context.execution_metadata
    assert restored.errors == context.errors
    assert restored.events == ()
    assert raw is not None
    assert '"events"' not in raw.payload


def test_repository_reports_missing_records() -> None:
    with pytest.raises(RecordNotFoundError):
        WorkflowRepository(InMemoryStorage()).get("wf-missing")


def test_session_lifecycle_is_immutable_and_deduplicated() -> None:
    repository = SessionRepository(InMemoryStorage())
    created_at = datetime(2026, 3, 1, tzinfo=UTC)
    original = repository.create(
        "session-1", created_at=created_at, user_preferences={"theme": "dark"}
    )
    accessed_at = created_at + timedelta(minutes=5)
    updated = repository.add_workflow("session-1", "wf-1", accessed_at=accessed_at)
    updated = repository.add_workflow("session-1", "wf-1", accessed_at=accessed_at)
    updated = repository.add_upload("session-1", "up-1", accessed_at=accessed_at)
    updated = repository.add_connector(
        "session-1", "connector-1", accessed_at=accessed_at
    )

    assert original.active_workflows == ()
    assert updated.active_workflows == ("wf-1",)
    assert updated.uploads == ("up-1",)
    assert updated.connector_configs == ("connector-1",)
    assert updated.last_accessed == accessed_at
    with pytest.raises(RecordAlreadyExistsError):
        repository.create("session-1")


def test_session_rejects_access_before_creation() -> None:
    repository = SessionRepository(InMemoryStorage())
    created = datetime(2026, 3, 2, tzinfo=UTC)
    repository.create("session-1", created_at=created)

    with pytest.raises(ValidationError):
        repository.touch("session-1", accessed_at=created - timedelta(seconds=1))


def test_connector_repository_uses_secret_references_only() -> None:
    storage = InMemoryStorage()
    repository = ConnectorRepository(storage)
    configuration = PostgresConnection(
        host="db.internal",
        database="analytics",
        username="reader",
        password="super-secret",
        table="sales",
    )
    reference = SecretReference(provider="vault", key="vizmind/postgres/password")

    record = repository.save(
        "connector-1", configuration, secret_references={"password": reference}
    )
    raw = storage.get("connectors", "connector-1")

    assert "password" not in record.configuration
    assert record.secret_references["password"] == reference
    assert raw is not None
    assert "super-secret" not in raw.payload
    assert "**********" not in raw.payload


def test_connector_repository_rejects_unreferenced_secrets() -> None:
    configuration = PostgresConnection(
        host="db.internal",
        database="analytics",
        username="reader",
        password="super-secret",
        table="sales",
    )

    with pytest.raises(SecretPersistenceError):
        ConnectorRepository(InMemoryStorage()).save("connector-1", configuration)


def test_upload_repository_round_trip() -> None:
    repository = UploadRepository(InMemoryStorage())
    created = datetime(2026, 4, 1, tzinfo=UTC)
    repository.save(
        upload_id="up-1",
        filename="sales.csv",
        format="csv",
        size_bytes=12,
        checksum="abc123",
        temporary_path=Path("temporary/sales.csv"),
        created_at=created,
    )

    restored = repository.get("up-1")
    assert restored.filename == "sales.csv"
    assert restored.created_at == created


def test_versioned_serialization_is_deterministic() -> None:
    serializer = VersionedSerializer()
    first = serializer.dumps("example", {"z": 1, "a": {"d": 2, "b": 1}})
    second = serializer.dumps("example", {"a": {"b": 1, "d": 2}, "z": 1})

    assert first == second
    assert first.startswith('{"kind":"example","payload":')


def test_serializer_migrates_legacy_payloads() -> None:
    serializer = VersionedSerializer()

    def migrate(envelope: dict[str, JsonValue]) -> dict[str, JsonValue]:
        payload = cast(dict[str, JsonValue], envelope["payload"])
        payload["migrated"] = True
        return {**envelope, "payload": payload, "schema_version": 1}

    serializer.register_migration(0, migrate)
    legacy = json.dumps(
        {"kind": "example", "payload": {"value": 1}, "schema_version": 0}
    )

    assert serializer.loads(legacy, expected_kind="example") == {
        "value": 1,
        "migrated": True,
    }


def test_serializer_rejects_missing_and_future_migrations() -> None:
    serializer = VersionedSerializer()
    with pytest.raises(MigrationError):
        serializer.loads(
            '{"kind":"example","payload":{},"schema_version":0}',
            expected_kind="example",
        )
    with pytest.raises(UnsupportedSchemaVersionError):
        serializer.loads(
            '{"kind":"example","payload":{},"schema_version":2}',
            expected_kind="example",
        )


def test_retention_removes_only_expired_resources(tmp_path: Path) -> None:
    storage = InMemoryStorage()
    uploads = UploadRepository(storage)
    workflows = WorkflowRepository(storage)
    sessions = SessionRepository(storage)
    now = datetime(2026, 5, 10, tzinfo=UTC)
    old = now - timedelta(days=10)
    temporary_file = tmp_path / "expired.csv"
    temporary_file.write_text("region,sales\nEMEA,120\n", encoding="utf-8")
    uploads.save(
        upload_id="up-expired",
        filename="expired.csv",
        format="csv",
        size_bytes=temporary_file.stat().st_size,
        checksum="checksum",
        temporary_path=temporary_file,
        created_at=old,
    )
    workflows.save(
        _workflow("wf-completed", WorkflowStatus.COMPLETED, old), saved_at=old
    )
    workflows.save(_workflow("wf-running", WorkflowStatus.RUNNING, old), saved_at=old)
    sessions.create("session-expired", created_at=old)
    manager = RetentionManager(
        uploads,
        workflows,
        sessions,
        RetentionPolicy(
            upload_ttl=timedelta(days=1),
            completed_workflow_ttl=timedelta(days=2),
            session_idle_ttl=timedelta(days=3),
        ),
    )

    report = manager.cleanup(now=now)

    assert report.uploads_removed == ("up-expired",)
    assert report.workflows_removed == ("wf-completed",)
    assert report.sessions_removed == ("session-expired",)
    assert not temporary_file.exists()
    assert workflows.get("wf-running").status is WorkflowStatus.RUNNING
