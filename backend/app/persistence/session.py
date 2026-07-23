"""Immutable session lifecycle repository."""

from datetime import UTC, datetime

from pydantic import JsonValue

from app.persistence.exceptions import RecordAlreadyExistsError
from app.persistence.models import Session
from app.persistence.repository import Repository
from app.persistence.serializers import VersionedSerializer
from app.persistence.storage import Storage


class SessionRepository(Repository[Session]):
    namespace = "sessions"
    kind = "session"

    def __init__(
        self, storage: Storage, *, serializer: VersionedSerializer | None = None
    ) -> None:
        super().__init__(storage, Session, serializer=serializer)

    def create(
        self,
        session_id: str,
        *,
        created_at: datetime | None = None,
        user_preferences: dict[str, JsonValue] | None = None,
    ) -> Session:
        if self._find(session_id) is not None:
            raise RecordAlreadyExistsError(f"Session '{session_id}' already exists")
        now = created_at or datetime.now(UTC)
        session = Session(
            session_id=session_id,
            created_at=now,
            last_accessed=now,
            user_preferences=user_preferences or {},
        )
        self._save(session_id, session)
        return session

    def get(self, session_id: str) -> Session:
        return self._get(session_id)

    def list(self) -> tuple[Session, ...]:
        return self._list()

    def touch(self, session_id: str, *, accessed_at: datetime | None = None) -> Session:
        session = self.get(session_id)
        updated = Session.model_validate(
            {
                **session.model_dump(),
                "last_accessed": accessed_at or datetime.now(UTC),
            }
        )
        self._save(session_id, updated)
        return updated

    def add_workflow(
        self, session_id: str, workflow_id: str, *, accessed_at: datetime | None = None
    ) -> Session:
        return self._append(
            session_id, "active_workflows", workflow_id, accessed_at=accessed_at
        )

    def add_upload(
        self, session_id: str, upload_id: str, *, accessed_at: datetime | None = None
    ) -> Session:
        return self._append(session_id, "uploads", upload_id, accessed_at=accessed_at)

    def add_connector(
        self,
        session_id: str,
        connector_id: str,
        *,
        accessed_at: datetime | None = None,
    ) -> Session:
        return self._append(
            session_id, "connector_configs", connector_id, accessed_at=accessed_at
        )

    def set_preferences(
        self,
        session_id: str,
        preferences: dict[str, JsonValue],
        *,
        accessed_at: datetime | None = None,
    ) -> Session:
        session = self.get(session_id)
        updated = Session.model_validate(
            {
                **session.model_dump(),
                "user_preferences": dict(preferences),
                "last_accessed": accessed_at or datetime.now(UTC),
            }
        )
        self._save(session_id, updated)
        return updated

    def _append(
        self,
        session_id: str,
        field: str,
        value: str,
        *,
        accessed_at: datetime | None,
    ) -> Session:
        session = self.get(session_id)
        current = tuple(getattr(session, field))
        values = current if value in current else (*current, value)
        updated = Session.model_validate(
            {
                **session.model_dump(),
                field: values,
                "last_accessed": accessed_at or datetime.now(UTC),
            }
        )
        self._save(session_id, updated)
        return updated
