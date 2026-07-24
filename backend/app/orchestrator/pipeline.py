"""Sequential immutable workflow pipeline execution."""

from collections.abc import Callable
from datetime import UTC, datetime
from time import perf_counter

from app.orchestrator.context import WorkflowContext
from app.orchestrator.exceptions import PipelineExecutionError, WorkflowStageError
from app.orchestrator.models import (
    STAGE_ORDER,
    ExecutionMetadata,
    InternalWorkflowEvent,
    StageCompleted,
    StageFailed,
    StageName,
    StageStarted,
    WorkflowCompleted,
    WorkflowErrorInfo,
    WorkflowStarted,
    WorkflowStatus,
)
from app.orchestrator.stages import WorkflowStage

Clock = Callable[[], datetime]
Timer = Callable[[], float]


class WorkflowPipeline:
    """Execute the canonical stages synchronously and in fixed order."""

    def __init__(
        self,
        stages: tuple[WorkflowStage, ...],
        *,
        clock: Clock | None = None,
        timer: Timer | None = None,
    ) -> None:
        self._stages = stages
        self._clock = clock or _utc_now
        self._timer = timer or perf_counter
        self._validate_stage_order()

    @property
    def stage_names(self) -> tuple[StageName, ...]:
        """Expose the immutable configured execution order."""
        return tuple(stage.name for stage in self._stages)

    def execute(self, context: WorkflowContext) -> WorkflowContext:
        """Run stages sequentially, preserving structured failures in context."""
        if context.status is not WorkflowStatus.PENDING:
            raise PipelineExecutionError(
                WorkflowErrorInfo(
                    code="invalid_initial_status",
                    message="WorkflowPipeline requires a pending context",
                    stage=StageName.DATASET,
                    exception_type="PipelineExecutionError",
                    details=(context.status.value,),
                )
            )
        started_at = self._clock()
        timer_started = self._timer()
        metadata = context.execution_metadata.model_copy(
            update={
                "started_at": started_at,
                "completed_at": None,
                "duration_ms": None,
                "completed_stages": (),
                "failed_stage": None,
            }
        )
        events: tuple[InternalWorkflowEvent, ...] = context.events + (
            WorkflowStarted(
                workflow_id=context.workflow_id,
                occurred_at=started_at,
            ),
        )
        current = context.model_copy(
            update={
                "status": WorkflowStatus.RUNNING,
                "execution_metadata": metadata,
                "events": events,
            }
        )
        validation_blocked = False

        for stage in self._stages:
            if stage.name is StageName.RENDERING and validation_blocked:
                return self._blocked_context(
                    current,
                    metadata,
                    events,
                    timer_started,
                )
            events += (
                StageStarted(
                    workflow_id=current.workflow_id,
                    occurred_at=self._clock(),
                    stage=stage.name,
                ),
            )
            current = current.model_copy(update={"events": events})
            try:
                next_context = stage.execute(current)
            except WorkflowStageError as error:
                completed_at = self._clock()
                events += (
                    StageFailed(
                        workflow_id=current.workflow_id,
                        occurred_at=completed_at,
                        stage=stage.name,
                        error_code=error.error.code,
                    ),
                )
                metadata = metadata.model_copy(
                    update={
                        "completed_at": completed_at,
                        "duration_ms": _duration_ms(self._timer() - timer_started),
                        "failed_stage": stage.name,
                    }
                )
                return current.model_copy(
                    update={
                        "status": WorkflowStatus.FAILED,
                        "execution_metadata": metadata,
                        "errors": current.errors + (error.error,),
                        "events": events,
                    }
                )

            completed_stages = metadata.completed_stages + (stage.name,)
            metadata = metadata.model_copy(
                update={"completed_stages": completed_stages}
            )
            events += (
                StageCompleted(
                    workflow_id=current.workflow_id,
                    occurred_at=self._clock(),
                    stage=stage.name,
                ),
            )
            current = next_context.model_copy(
                update={"execution_metadata": metadata, "events": events}
            )
            if stage.name is StageName.VALIDATION:
                report = current.validation_report
                validation_blocked = report is not None and not report.is_valid

        completed_at = self._clock()
        events += (
            WorkflowCompleted(
                workflow_id=current.workflow_id,
                occurred_at=completed_at,
            ),
        )
        metadata = metadata.model_copy(
            update={
                "completed_at": completed_at,
                "duration_ms": _duration_ms(self._timer() - timer_started),
            }
        )
        return current.model_copy(
            update={
                "status": WorkflowStatus.COMPLETED,
                "execution_metadata": metadata,
                "events": events,
            }
        )

    def _blocked_context(
        self,
        current: WorkflowContext,
        metadata: ExecutionMetadata,
        events: tuple[InternalWorkflowEvent, ...],
        timer_started: float,
    ) -> WorkflowContext:
        """Fail after diagnostic explanation without entering rendering."""
        completed_at = self._clock()
        error = WorkflowErrorInfo(
            code="validation_blocked",
            message="Constraint validation rejected the visualization plan",
            stage=StageName.VALIDATION,
            exception_type="ValidationBlockedError",
            details=tuple(
                issue.rule_id
                for issue in (
                    current.validation_report.errors
                    if current.validation_report
                    else []
                )
            ),
        )
        blocked_events = events + (
            StageFailed(
                workflow_id=current.workflow_id,
                occurred_at=completed_at,
                stage=StageName.VALIDATION,
                error_code=error.code,
            ),
        )
        failed_metadata = metadata.model_copy(
            update={
                "completed_at": completed_at,
                "duration_ms": _duration_ms(self._timer() - timer_started),
                "failed_stage": StageName.VALIDATION,
            }
        )
        return current.model_copy(
            update={
                "status": WorkflowStatus.FAILED,
                "execution_metadata": failed_metadata,
                "errors": current.errors + (error,),
                "events": blocked_events,
            }
        )

    def _validate_stage_order(self) -> None:
        configured = tuple(stage.name for stage in self._stages)
        if configured != STAGE_ORDER:
            raise PipelineExecutionError(
                WorkflowErrorInfo(
                    code="invalid_stage_order",
                    message="Workflow stages must use the canonical execution order",
                    stage=StageName.DATASET,
                    exception_type="PipelineExecutionError",
                    details=tuple(stage.value for stage in configured),
                )
            )


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _duration_ms(duration_seconds: float) -> float:
    return round(max(0.0, duration_seconds * 1000), 3)


def pending_metadata(workflow_id: str, framework_version: str) -> ExecutionMetadata:
    """Build metadata before the pipeline establishes execution timestamps."""
    return ExecutionMetadata(
        workflow_id=workflow_id,
        framework_version=framework_version,
    )
