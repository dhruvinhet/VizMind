"""Immutable persisted records, sessions, and retention models."""

from datetime import datetime, timedelta
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    StringConstraints,
    model_validator,
)

from app.connectors.models import SourceType
from app.orchestrator.context import WorkflowContext
from app.orchestrator.models import WorkflowStatus

NonEmptyString = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class SecretReference(BaseModel):
    """Opaque pointer to a secret held by an external provider."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    provider: NonEmptyString
    key: NonEmptyString
    version: str | None = None


class PersistedConnectorConfiguration(BaseModel):
    """Secret-free connector metadata safe for durable storage."""

    model_config = ConfigDict(extra="ignore", frozen=True)

    connector_id: NonEmptyString
    source_type: SourceType
    configuration: dict[str, JsonValue]
    secret_references: dict[str, SecretReference] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime


class PersistedUpload(BaseModel):
    """Durable metadata for one temporary uploaded asset."""

    model_config = ConfigDict(extra="ignore", frozen=True)

    upload_id: NonEmptyString
    filename: NonEmptyString
    format: Literal["csv", "xlsx", "json", "parquet"]
    size_bytes: int = Field(ge=0)
    checksum: NonEmptyString
    temporary_path: Path
    created_at: datetime
    expires_at: datetime | None = None


class PersistedWorkflow(BaseModel):
    """Complete immutable workflow snapshot without internal events."""

    model_config = ConfigDict(extra="ignore", frozen=True)

    workflow_id: NonEmptyString
    status: WorkflowStatus
    context: WorkflowContext
    saved_at: datetime
    expires_at: datetime | None = None

    @model_validator(mode="after")
    def validate_identity(self) -> Self:
        if self.context.workflow_id != self.workflow_id:
            raise ValueError("Workflow snapshot identifiers must match")
        if self.context.status is not self.status:
            raise ValueError("Workflow snapshot status must match its context")
        return self


class Session(BaseModel):
    """Immutable user-agnostic persistence session."""

    model_config = ConfigDict(extra="ignore", frozen=True)

    session_id: NonEmptyString
    created_at: datetime
    last_accessed: datetime
    active_workflows: tuple[NonEmptyString, ...] = Field(default_factory=tuple)
    uploads: tuple[NonEmptyString, ...] = Field(default_factory=tuple)
    connector_configs: tuple[NonEmptyString, ...] = Field(default_factory=tuple)
    user_preferences: dict[str, JsonValue] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_timestamps(self) -> Self:
        if self.last_accessed < self.created_at:
            raise ValueError("last_accessed cannot precede created_at")
        return self


class RetentionPolicy(BaseModel):
    """Configurable age limits applied by the cleanup coordinator."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    upload_ttl: timedelta = timedelta(days=1)
    completed_workflow_ttl: timedelta = timedelta(days=30)
    session_idle_ttl: timedelta = timedelta(days=7)
    delete_temporary_files: bool = True

    @model_validator(mode="after")
    def validate_positive_durations(self) -> Self:
        if any(
            value <= timedelta(0)
            for value in (
                self.upload_ttl,
                self.completed_workflow_ttl,
                self.session_idle_ttl,
            )
        ):
            raise ValueError("Retention durations must be positive")
        return self


class CleanupReport(BaseModel):
    """Deterministic summary of one retention pass."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    uploads_removed: tuple[str, ...] = Field(default_factory=tuple)
    workflows_removed: tuple[str, ...] = Field(default_factory=tuple)
    sessions_removed: tuple[str, ...] = Field(default_factory=tuple)
    temporary_files_removed: tuple[str, ...] = Field(default_factory=tuple)
