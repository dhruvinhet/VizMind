"""Per-application REST dependencies and transient resource stores."""

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import RLock
from types import MappingProxyType
from typing import Literal

from fastapi import Request

from app.api.exceptions import BadRequestError, ResourceNotFoundError
from app.api.schemas import UploadRequest
from app.dependencies.container import ApplicationContainer
from app.orchestrator.context import WorkflowContext
from app.orchestrator.engine import WorkflowEngine
from app.rendering.adapter import RendererName

type UploadFormat = Literal["csv", "xlsx", "json"]
SUPPORTED_UPLOAD_FORMATS: Mapping[str, UploadFormat] = MappingProxyType(
    {".csv": "csv", ".xlsx": "xlsx", ".json": "json"}
)


@dataclass(frozen=True, slots=True)
class UploadedAsset:
    """Internal metadata for one temporarily stored upload."""

    upload_id: str
    filename: str
    format: UploadFormat
    size_bytes: int
    checksum: str
    path: Path


class TemporaryUploadStore:
    """Application-scoped temporary file storage with explicit cleanup."""

    def __init__(self) -> None:
        self._directory = TemporaryDirectory(prefix="vizmind-api-")
        self._root = Path(self._directory.name)
        self._assets: dict[str, UploadedAsset] = {}
        self._lock = RLock()

    def save(self, request: UploadRequest, content: bytes) -> UploadedAsset:
        """Validate and store one complete upload in the temporary directory."""
        filename = request.filename.replace("\\", "/").rsplit("/", 1)[-1]
        suffix = Path(filename).suffix.lower()
        if suffix not in SUPPORTED_UPLOAD_FORMATS:
            raise BadRequestError(
                "unsupported_upload_type",
                "Only CSV, XLSX, and JSON uploads are supported",
                field="file",
            )
        if not content:
            raise BadRequestError(
                "empty_upload",
                "Uploaded file must not be empty",
                field="file",
            )
        checksum = hashlib.sha256(content).hexdigest()
        identifier = hashlib.sha256((checksum + suffix).encode()).hexdigest()[:24]
        upload_id = f"up_{identifier}"
        path = self._root / f"{upload_id}{suffix}"
        path.write_bytes(content)
        asset = UploadedAsset(
            upload_id=upload_id,
            filename=filename,
            format=SUPPORTED_UPLOAD_FORMATS[suffix],
            size_bytes=len(content),
            checksum=checksum,
            path=path,
        )
        with self._lock:
            self._assets[upload_id] = asset
        return asset

    def get(self, upload_id: str) -> UploadedAsset:
        """Resolve one upload or return a structured 404 error."""
        with self._lock:
            asset = self._assets.get(upload_id)
        if asset is None or not asset.path.is_file():
            raise ResourceNotFoundError(
                "upload_not_found",
                "The requested upload does not exist",
            )
        return asset

    def close(self) -> None:
        """Remove every temporary upload owned by this application."""
        with self._lock:
            self._assets.clear()
        self._directory.cleanup()


class WorkflowContextStore:
    """Application-scoped in-memory cache for workflow retrieval endpoints."""

    def __init__(self) -> None:
        self._contexts: dict[str, WorkflowContext] = {}
        self._lock = RLock()

    def put(self, context: WorkflowContext) -> None:
        """Retain one immutable context for the application lifetime."""
        with self._lock:
            self._contexts[context.workflow_id] = context

    def get(self, workflow_id: str) -> WorkflowContext:
        """Resolve a workflow context or return a structured 404 error."""
        with self._lock:
            context = self._contexts.get(workflow_id)
        if context is None:
            raise ResourceNotFoundError(
                "workflow_not_found",
                "The requested workflow does not exist",
            )
        return context


@dataclass(frozen=True, slots=True)
class ApiDependencies:
    """Per-application dependency graph for the Sprint 9 transport."""

    workflow_engines: Mapping[RendererName, WorkflowEngine]
    uploads: TemporaryUploadStore
    workflows: WorkflowContextStore
    framework_version: str
    service_name: str

    @classmethod
    def build(cls, container: ApplicationContainer) -> "ApiDependencies":
        """Compose REST dependencies from the existing application container."""
        engines = {
            RendererName.VEGA_LITE: WorkflowEngine(
                container.semantic_service,
                renderer_name=RendererName.VEGA_LITE,
                framework_version=container.settings.version,
            )
        }
        return cls(
            workflow_engines=MappingProxyType(engines),
            uploads=TemporaryUploadStore(),
            workflows=WorkflowContextStore(),
            framework_version=container.settings.version,
            service_name=container.settings.service_name,
        )

    @property
    def available_renderers(self) -> tuple[RendererName, ...]:
        """Return registered API workflow engines in stable order."""
        return tuple(sorted(self.workflow_engines, key=lambda name: name.value))

    def engine_for(self, renderer_name: RendererName) -> WorkflowEngine:
        """Resolve a configured engine for an already validated renderer name."""
        try:
            return self.workflow_engines[renderer_name]
        except KeyError as error:
            raise BadRequestError(
                "renderer_not_available",
                "The requested renderer is not available",
                field="renderer.renderer",
            ) from error

    def close(self) -> None:
        """Release application-scoped temporary resources."""
        self.uploads.close()


def get_api_dependencies(request: Request) -> ApiDependencies:
    """Resolve the application-scoped REST dependency graph."""
    dependencies: ApiDependencies = request.app.state.api_dependencies
    return dependencies
