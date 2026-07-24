"""Per-application REST dependencies and bounded durable resource stores."""

import hashlib
import os
import zipfile
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import BoundedSemaphore, RLock
from types import MappingProxyType
from typing import TYPE_CHECKING, Literal
from uuid import uuid4

from fastapi import Request

from app.api.exceptions import (
    BadRequestError,
    PayloadTooLargeError,
    ResourceNotFoundError,
    TooManyRequestsError,
    UnsupportedMediaTypeError,
)
from app.api.schemas import UploadRequest
from app.config.settings import Environment
from app.data.analyzer import DatasetAnalyzer
from app.data.loader import DataLoadLimits, DatasetLoader
from app.dependencies.container import ApplicationContainer
from app.orchestrator.context import WorkflowContext
from app.orchestrator.engine import WorkflowEngine
from app.persistence.exceptions import PersistenceError, RecordNotFoundError
from app.persistence.models import RetentionPolicy
from app.persistence.retention import RetentionManager
from app.persistence.session import SessionRepository
from app.persistence.storage import InMemoryStorage, SQLiteStorage, Storage
from app.persistence.upload_store import UploadRepository
from app.persistence.workflow_store import WorkflowRepository
from app.providers.base import LLMProvider
from app.rendering.adapter import RendererName

if TYPE_CHECKING:
    from fastapi import UploadFile

type UploadFormat = Literal["csv", "xlsx", "json", "parquet"]
SUPPORTED_UPLOAD_FORMATS: Mapping[str, UploadFormat] = MappingProxyType(
    {
        ".csv": "csv",
        ".xlsx": "xlsx",
        ".json": "json",
        ".parquet": "parquet",
        ".pq": "parquet",
    }
)
ALLOWED_CONTENT_TYPES: Mapping[UploadFormat, frozenset[str]] = MappingProxyType(
    {
        "csv": frozenset({"text/csv", "application/csv", "text/plain"}),
        "xlsx": frozenset(
            {"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}
        ),
        "json": frozenset({"application/json", "text/json", "text/plain"}),
        "parquet": frozenset(
            {"application/vnd.apache.parquet", "application/octet-stream"}
        ),
    }
)


@dataclass(frozen=True, slots=True)
class UploadedAsset:
    """Internal metadata for one stored upload."""

    upload_id: str
    filename: str
    format: UploadFormat
    size_bytes: int
    checksum: str
    path: Path


class TemporaryUploadStore:
    """Bounded file storage backed by the persistence repository."""

    def __init__(
        self,
        repository: UploadRepository | None = None,
        *,
        root: Path | None = None,
        max_bytes: int = 25 * 1024 * 1024,
        ttl: timedelta = timedelta(days=1),
        max_xlsx_entries: int = 10_000,
        max_xlsx_expanded_bytes: int = 250 * 1024 * 1024,
        max_xlsx_compression_ratio: float = 100.0,
    ) -> None:
        self._owned_storage: Storage | None = None
        if repository is None:
            self._owned_storage = InMemoryStorage()
            repository = UploadRepository(self._owned_storage)
        self._repository = repository
        self._temporary_directory = (
            TemporaryDirectory(prefix="vizmind-api-") if root is None else None
        )
        resolved_root = (
            Path(self._temporary_directory.name)
            if self._temporary_directory is not None
            else root
        )
        if resolved_root is None:
            raise ValueError("Upload root could not be established")
        self._root: Path = resolved_root
        self._root.mkdir(parents=True, exist_ok=True)
        self._max_bytes = max_bytes
        self._ttl = ttl
        self._max_xlsx_entries = max_xlsx_entries
        self._max_xlsx_expanded_bytes = max_xlsx_expanded_bytes
        self._max_xlsx_compression_ratio = max_xlsx_compression_ratio
        self._lock = RLock()

    def save(self, request: UploadRequest, content: bytes) -> UploadedAsset:
        """Store an already-bounded upload while preserving the legacy API."""
        if len(content) > self._max_bytes:
            raise self._too_large()
        temporary = self._root / f".{uuid4().hex}.part"
        try:
            temporary.write_bytes(content)
            return self._finalize(request, temporary, len(content))
        except Exception:
            temporary.unlink(missing_ok=True)
            raise

    async def save_upload(
        self,
        request: UploadRequest,
        upload: "UploadFile",
    ) -> UploadedAsset:
        """Stream one multipart upload to disk with a strict byte limit."""
        self._validate_declared_type(request)
        temporary = self._root / f".{uuid4().hex}.part"
        size = 0
        try:
            with temporary.open("xb") as destination:
                while chunk := await upload.read(1024 * 1024):
                    size += len(chunk)
                    if size > self._max_bytes:
                        raise self._too_large()
                    destination.write(chunk)
            return self._finalize(request, temporary, size)
        except Exception:
            temporary.unlink(missing_ok=True)
            raise
        finally:
            await upload.close()

    def get(self, upload_id: str) -> UploadedAsset:
        """Resolve one unexpired upload from shared repository state."""
        try:
            persisted = self._repository.get(upload_id)
        except (RecordNotFoundError, PersistenceError) as error:
            raise self._not_found() from error
        if persisted.expires_at is not None and persisted.expires_at <= datetime.now(
            UTC
        ):
            persisted.temporary_path.unlink(missing_ok=True)
            self._repository.delete(upload_id)
            raise self._not_found()
        if not persisted.temporary_path.is_file():
            self._repository.delete(upload_id)
            raise self._not_found()
        return UploadedAsset(
            upload_id=persisted.upload_id,
            filename=persisted.filename,
            format=persisted.format,
            size_bytes=persisted.size_bytes,
            checksum=persisted.checksum,
            path=persisted.temporary_path,
        )

    def close(self) -> None:
        """Release only resources owned by this store."""
        if self._temporary_directory is not None:
            self._temporary_directory.cleanup()
        if self._owned_storage is not None:
            self._owned_storage.close()

    def _finalize(
        self,
        request: UploadRequest,
        temporary: Path,
        size: int,
    ) -> UploadedAsset:
        filename, suffix, upload_format = self._validated_metadata(request)
        if size == 0:
            raise BadRequestError(
                "empty_upload",
                "Uploaded file must not be empty",
                field="file",
            )
        self._validate_signature(temporary, upload_format)
        checksum = _checksum(temporary)
        upload_id = f"up_{uuid4().hex[:24]}"
        path = self._root / f"{upload_id}{suffix}"
        with self._lock:
            os.replace(temporary, path)
            try:
                self._repository.save(
                    upload_id=upload_id,
                    filename=filename,
                    format=upload_format,
                    size_bytes=size,
                    checksum=checksum,
                    temporary_path=path,
                    expires_at=datetime.now(UTC) + self._ttl,
                )
            except Exception:
                path.unlink(missing_ok=True)
                raise
        return UploadedAsset(
            upload_id=upload_id,
            filename=filename,
            format=upload_format,
            size_bytes=size,
            checksum=checksum,
            path=path,
        )

    def _validated_metadata(
        self,
        request: UploadRequest,
    ) -> tuple[str, str, UploadFormat]:
        filename = request.filename.replace("\\", "/").rsplit("/", 1)[-1]
        if len(filename) > 255 or any(ord(character) < 32 for character in filename):
            raise BadRequestError(
                "invalid_upload_filename",
                "Uploaded filename contains unsafe characters or is too long",
                field="file",
            )
        suffix = Path(filename).suffix.lower()
        if suffix not in SUPPORTED_UPLOAD_FORMATS:
            raise UnsupportedMediaTypeError(
                "unsupported_upload_type",
                "Only CSV, XLSX, JSON, and Parquet uploads are supported",
                field="file",
            )
        upload_format = SUPPORTED_UPLOAD_FORMATS[suffix]
        return filename, suffix, upload_format

    def _validate_declared_type(self, request: UploadRequest) -> None:
        _, _, upload_format = self._validated_metadata(request)
        content_type = (request.content_type or "").partition(";")[0].strip().lower()
        if content_type and content_type not in ALLOWED_CONTENT_TYPES[upload_format]:
            raise UnsupportedMediaTypeError(
                "upload_media_type_mismatch",
                "Uploaded media type does not match the file extension",
                field="file",
            )

    def _validate_signature(self, path: Path, upload_format: UploadFormat) -> None:
        self._validate_declared_type(UploadRequest(filename=f"source.{upload_format}"))
        with path.open("rb") as source:
            prefix = source.read(4096)
        if upload_format == "json":
            stripped = prefix.lstrip(b"\xef\xbb\xbf \t\r\n")
            if not stripped.startswith((b"{", b"[")):
                raise UnsupportedMediaTypeError(
                    "invalid_json_signature",
                    "JSON upload does not begin with an object or array",
                    field="file",
                )
        elif upload_format == "csv":
            if b"\x00" in prefix:
                raise UnsupportedMediaTypeError(
                    "invalid_csv_signature",
                    "CSV upload contains binary null bytes",
                    field="file",
                )
        elif upload_format == "xlsx":
            self._validate_xlsx_archive(path)
        else:
            if path.stat().st_size < 8:
                raise UnsupportedMediaTypeError(
                    "invalid_parquet_signature",
                    "Parquet upload does not contain a valid Parquet signature",
                    field="file",
                )
            with path.open("rb") as source:
                source.seek(-4, os.SEEK_END)
                trailer = source.read(4)
            if prefix[:4] != b"PAR1" or trailer != b"PAR1":
                raise UnsupportedMediaTypeError(
                    "invalid_parquet_signature",
                    "Parquet upload does not contain a valid Parquet signature",
                    field="file",
                )

    def _validate_xlsx_archive(self, path: Path) -> None:
        try:
            with zipfile.ZipFile(path) as archive:
                entries = archive.infolist()
                names = {entry.filename.casefold() for entry in entries}
                if "[content_types].xml" not in names or "xl/workbook.xml" not in names:
                    raise ValueError("missing workbook entries")
                if any(name.endswith("vbaproject.bin") for name in names):
                    raise ValueError("macro-enabled workbooks are not allowed")
                expanded = sum(entry.file_size for entry in entries)
                compressed = sum(max(entry.compress_size, 1) for entry in entries)
                if len(entries) > self._max_xlsx_entries:
                    raise self._too_large("Excel archive contains too many entries")
                if expanded > self._max_xlsx_expanded_bytes:
                    raise self._too_large("Excel archive expands beyond the safe limit")
                if expanded / max(compressed, 1) > self._max_xlsx_compression_ratio:
                    raise self._too_large(
                        "Excel archive has an unsafe compression ratio"
                    )
        except PayloadTooLargeError:
            raise
        except (OSError, ValueError, zipfile.BadZipFile) as error:
            raise UnsupportedMediaTypeError(
                "invalid_xlsx_signature",
                "XLSX upload is not a safe Office workbook",
                field="file",
            ) from error

    def _too_large(self, message: str | None = None) -> PayloadTooLargeError:
        return PayloadTooLargeError(
            "upload_too_large",
            message or f"Upload exceeds the {self._max_bytes}-byte limit",
            field="file",
        )

    @staticmethod
    def _not_found() -> ResourceNotFoundError:
        return ResourceNotFoundError(
            "upload_not_found",
            "The requested upload does not exist",
        )


class WorkflowContextStore:
    """TTL-bounded workflow repository adapter."""

    def __init__(
        self,
        repository: WorkflowRepository | None = None,
        *,
        ttl: timedelta = timedelta(days=30),
    ) -> None:
        self._owned_storage: Storage | None = None
        if repository is None:
            self._owned_storage = InMemoryStorage()
            repository = WorkflowRepository(self._owned_storage)
        self._repository = repository
        self._ttl = ttl

    def put(self, context: WorkflowContext) -> None:
        self._repository.save(
            context,
            expires_at=datetime.now(UTC) + self._ttl,
        )

    def get(self, workflow_id: str) -> WorkflowContext:
        try:
            snapshot = self._repository.get_snapshot(workflow_id)
        except (RecordNotFoundError, PersistenceError) as error:
            raise self._not_found() from error
        if snapshot.expires_at is not None and snapshot.expires_at <= datetime.now(UTC):
            self._repository.delete(workflow_id)
            raise self._not_found()
        return snapshot.context

    def close(self) -> None:
        if self._owned_storage is not None:
            self._owned_storage.close()

    @staticmethod
    def _not_found() -> ResourceNotFoundError:
        return ResourceNotFoundError(
            "workflow_not_found",
            "The requested workflow does not exist",
        )


class WorkflowAdmissionController:
    """Bound concurrent synchronous workflow executions per application."""

    def __init__(self, capacity: int = 4) -> None:
        self._semaphore = BoundedSemaphore(capacity)

    @contextmanager
    def slot(self) -> Iterator[None]:
        if not self._semaphore.acquire(blocking=False):
            raise TooManyRequestsError(
                "workflow_capacity_exceeded",
                "Workflow capacity is currently exhausted; retry later",
            )
        try:
            yield
        finally:
            self._semaphore.release()


@dataclass(frozen=True, slots=True)
class ApiDependencies:
    """Per-application dependency graph for the REST transport."""

    workflow_engines: Mapping[RendererName, WorkflowEngine]
    uploads: TemporaryUploadStore
    workflows: WorkflowContextStore
    framework_version: str
    service_name: str
    storage: Storage | None = None
    retention: RetentionManager | None = None
    provider: LLMProvider | None = None
    health_check_timeout_seconds: float = 2.0
    workflow_admission: WorkflowAdmissionController = field(
        default_factory=WorkflowAdmissionController
    )

    @classmethod
    def build(cls, container: ApplicationContainer) -> "ApiDependencies":
        settings = container.settings
        limits = DataLoadLimits(
            max_file_bytes=settings.max_upload_bytes,
            max_rows=settings.max_dataset_rows,
            max_columns=settings.max_dataset_columns,
            max_cells=settings.max_dataset_cells,
            max_cell_characters=settings.max_cell_characters,
            max_xlsx_entries=settings.max_xlsx_entries,
            max_xlsx_expanded_bytes=settings.max_xlsx_expanded_bytes,
            max_xlsx_compression_ratio=settings.max_xlsx_compression_ratio,
        )
        analyzer = DatasetAnalyzer(loader=DatasetLoader(limits))
        engines = {
            RendererName.VEGA_LITE: WorkflowEngine(
                container.semantic_service,
                dataset_analyzer=analyzer,
                renderer_name=RendererName.VEGA_LITE,
                framework_version=settings.version,
            )
        }
        if settings.environment is Environment.TESTING:
            storage: Storage = InMemoryStorage()
            upload_root: Path | None = None
        else:
            settings.data_directory.mkdir(parents=True, exist_ok=True)
            storage = SQLiteStorage(settings.data_directory / "vizmind.sqlite3")
            upload_root = settings.data_directory / "uploads"
        upload_repository = UploadRepository(storage)
        workflow_repository = WorkflowRepository(storage)
        session_repository = SessionRepository(storage)
        upload_ttl = timedelta(seconds=settings.upload_ttl_seconds)
        workflow_ttl = timedelta(seconds=settings.workflow_ttl_seconds)
        retention = RetentionManager(
            upload_repository,
            workflow_repository,
            session_repository,
            RetentionPolicy(
                upload_ttl=upload_ttl,
                completed_workflow_ttl=workflow_ttl,
            ),
        )
        retention.cleanup()
        return cls(
            workflow_engines=MappingProxyType(engines),
            uploads=TemporaryUploadStore(
                upload_repository,
                root=upload_root,
                max_bytes=settings.max_upload_bytes,
                ttl=upload_ttl,
                max_xlsx_entries=settings.max_xlsx_entries,
                max_xlsx_expanded_bytes=settings.max_xlsx_expanded_bytes,
                max_xlsx_compression_ratio=settings.max_xlsx_compression_ratio,
            ),
            workflows=WorkflowContextStore(
                workflow_repository,
                ttl=workflow_ttl,
            ),
            framework_version=settings.version,
            service_name=settings.service_name,
            storage=storage,
            retention=retention,
            provider=(
                None
                if settings.environment is Environment.TESTING
                else container.llm_provider
            ),
            health_check_timeout_seconds=settings.health_check_timeout_seconds,
            workflow_admission=WorkflowAdmissionController(
                settings.max_concurrent_workflows
            ),
        )

    @property
    def available_renderers(self) -> tuple[RendererName, ...]:
        return tuple(sorted(self.workflow_engines, key=lambda name: name.value))

    def engine_for(self, renderer_name: RendererName) -> WorkflowEngine:
        try:
            return self.workflow_engines[renderer_name]
        except KeyError as error:
            raise BadRequestError(
                "renderer_not_available",
                "The requested renderer is not available",
                field="renderer.renderer",
            ) from error

    def cleanup(self) -> None:
        if self.retention is not None:
            self.retention.cleanup()

    def close(self) -> None:
        self.uploads.close()
        self.workflows.close()
        if self.storage is not None:
            self.storage.close()


def get_api_dependencies(request: Request) -> ApiDependencies:
    dependencies: ApiDependencies = request.app.state.api_dependencies
    return dependencies


def _checksum(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
