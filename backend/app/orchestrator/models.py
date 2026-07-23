"""Workflow status, execution metadata, errors, and internal event models."""

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

NonEmptyString = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class WorkflowStatus(StrEnum):
    """Lifecycle states of one workflow execution."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class StageName(StrEnum):
    """Canonical workflow stages in mandatory execution order."""

    DATASET = "dataset"
    SEMANTIC = "semantic"
    PLANNING = "planning"
    VALIDATION = "validation"
    EXPLANATION = "explanation"
    RENDERING = "rendering"


STAGE_ORDER = tuple(StageName)


class WorkflowErrorInfo(BaseModel):
    """Structured failure information retained by a workflow context."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    code: NonEmptyString
    message: NonEmptyString
    stage: StageName
    exception_type: NonEmptyString
    details: tuple[NonEmptyString, ...] = Field(default_factory=tuple)


class ExecutionMetadata(BaseModel):
    """Timing and stage progress metadata for one workflow execution."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    workflow_id: NonEmptyString
    started_at: datetime | None = None
    completed_at: datetime | None = None
    duration_ms: float | None = Field(default=None, ge=0.0)
    completed_stages: tuple[StageName, ...] = Field(default_factory=tuple)
    failed_stage: StageName | None = None
    framework_version: NonEmptyString


class WorkflowEvent(BaseModel):
    """Base fields shared by internal synchronous workflow events."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    workflow_id: NonEmptyString
    occurred_at: datetime
    stage: StageName | None = None


class WorkflowStarted(WorkflowEvent):
    """Emitted when sequential pipeline execution begins."""

    event_type: Literal["workflow_started"] = "workflow_started"


class WorkflowCompleted(WorkflowEvent):
    """Emitted when every configured stage has completed."""

    event_type: Literal["workflow_completed"] = "workflow_completed"


class StageStarted(WorkflowEvent):
    """Emitted immediately before invoking one stage."""

    stage: StageName
    event_type: Literal["stage_started"] = "stage_started"


class StageCompleted(WorkflowEvent):
    """Emitted after one stage returns a new context."""

    stage: StageName
    event_type: Literal["stage_completed"] = "stage_completed"


class StageFailed(WorkflowEvent):
    """Emitted when one stage returns a structured failure."""

    stage: StageName
    error_code: NonEmptyString
    event_type: Literal["stage_failed"] = "stage_failed"


type InternalWorkflowEvent = (
    WorkflowStarted | WorkflowCompleted | StageStarted | StageCompleted | StageFailed
)
