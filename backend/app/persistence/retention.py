"""Configurable cleanup coordination across persistence repositories."""

from datetime import UTC, datetime

from app.orchestrator.models import WorkflowStatus
from app.persistence.models import CleanupReport, RetentionPolicy
from app.persistence.session import SessionRepository
from app.persistence.upload_store import UploadRepository
from app.persistence.workflow_store import WorkflowRepository


class RetentionManager:
    """Apply age policies without coupling repositories to filesystem cleanup."""

    def __init__(
        self,
        uploads: UploadRepository,
        workflows: WorkflowRepository,
        sessions: SessionRepository,
        policy: RetentionPolicy,
    ) -> None:
        self._uploads = uploads
        self._workflows = workflows
        self._sessions = sessions
        self._policy = policy

    def cleanup(self, *, now: datetime | None = None) -> CleanupReport:
        current = now or datetime.now(UTC)
        removed_uploads: list[str] = []
        removed_files: list[str] = []
        for upload in self._uploads.list():
            expires_at = (
                upload.expires_at or upload.created_at + self._policy.upload_ttl
            )
            if expires_at > current:
                continue
            if self._policy.delete_temporary_files and upload.temporary_path.is_file():
                upload.temporary_path.unlink()
                removed_files.append(str(upload.temporary_path))
            self._uploads.delete(upload.upload_id)
            removed_uploads.append(upload.upload_id)

        removed_workflows: list[str] = []
        for workflow in self._workflows.list():
            completed_at = workflow.context.execution_metadata.completed_at
            retention_start = completed_at or workflow.saved_at
            expires_at = (
                workflow.expires_at
                or retention_start + self._policy.completed_workflow_ttl
            )
            if (
                workflow.status
                in {
                    WorkflowStatus.COMPLETED,
                    WorkflowStatus.FAILED,
                }
                and expires_at <= current
            ):
                self._workflows.delete(workflow.workflow_id)
                removed_workflows.append(workflow.workflow_id)

        removed_sessions: list[str] = []
        for session in self._sessions.list():
            if session.last_accessed + self._policy.session_idle_ttl <= current:
                self._sessions.delete(session.session_id)
                removed_sessions.append(session.session_id)

        return CleanupReport(
            uploads_removed=tuple(removed_uploads),
            workflows_removed=tuple(removed_workflows),
            sessions_removed=tuple(removed_sessions),
            temporary_files_removed=tuple(removed_files),
        )
