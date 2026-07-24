"""Repository for durable upload metadata."""

from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from app.persistence.models import PersistedUpload
from app.persistence.repository import Repository
from app.persistence.serializers import VersionedSerializer
from app.persistence.storage import Storage


class UploadRepository(Repository[PersistedUpload]):
    namespace = "uploads"
    kind = "upload"

    def __init__(
        self, storage: Storage, *, serializer: VersionedSerializer | None = None
    ) -> None:
        super().__init__(storage, PersistedUpload, serializer=serializer)

    def save(
        self,
        *,
        upload_id: str,
        filename: str,
        format: Literal["csv", "xlsx", "json", "parquet"],
        size_bytes: int,
        checksum: str,
        temporary_path: str | Path,
        created_at: datetime | None = None,
        expires_at: datetime | None = None,
    ) -> PersistedUpload:
        upload = PersistedUpload(
            upload_id=upload_id,
            filename=filename,
            format=format,
            size_bytes=size_bytes,
            checksum=checksum,
            temporary_path=Path(temporary_path),
            created_at=created_at or datetime.now(UTC),
            expires_at=expires_at,
        )
        self._save(upload.upload_id, upload)
        return upload

    def get(self, upload_id: str) -> PersistedUpload:
        return self._get(upload_id)

    def list(self) -> tuple[PersistedUpload, ...]:
        return self._list()
