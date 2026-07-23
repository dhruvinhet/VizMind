"""Repository for complete immutable workflow snapshots."""

from datetime import UTC, datetime

from app.orchestrator.context import WorkflowContext
from app.persistence.models import PersistedWorkflow
from app.persistence.repository import Repository
from app.persistence.serializers import VersionedSerializer, workflow_payload
from app.persistence.storage import Storage


class WorkflowRepository(Repository[PersistedWorkflow]):
    namespace = "workflows"
    kind = "workflow"

    def __init__(
        self, storage: Storage, *, serializer: VersionedSerializer | None = None
    ) -> None:
        super().__init__(storage, PersistedWorkflow, serializer=serializer)

    def save(
        self,
        context: WorkflowContext,
        *,
        saved_at: datetime | None = None,
        expires_at: datetime | None = None,
    ) -> PersistedWorkflow:
        # Round-trip through the dedicated serializer to guarantee event exclusion.
        clean_context = WorkflowContext.model_validate(workflow_payload(context))
        snapshot = PersistedWorkflow(
            workflow_id=context.workflow_id,
            status=context.status,
            context=clean_context,
            saved_at=saved_at or datetime.now(UTC),
            expires_at=expires_at,
        )
        self._save(snapshot.workflow_id, snapshot)
        return snapshot

    def get(self, workflow_id: str) -> WorkflowContext:
        return self._get(workflow_id).context

    def get_snapshot(self, workflow_id: str) -> PersistedWorkflow:
        return self._get(workflow_id)

    def list(self) -> tuple[PersistedWorkflow, ...]:
        return self._list()
