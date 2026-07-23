"""Structured workflow stage and pipeline exceptions."""

from app.orchestrator.models import WorkflowErrorInfo


class WorkflowStageError(Exception):
    """Base exception for a failed stage invocation."""

    def __init__(self, error: WorkflowErrorInfo) -> None:
        self.error = error
        super().__init__(error.message)


class DatasetStageError(WorkflowStageError):
    """Raised when dataset analysis fails."""


class SemanticStageError(WorkflowStageError):
    """Raised when semantic understanding fails."""


class PlanningStageError(WorkflowStageError):
    """Raised when symbolic planning fails."""


class ValidationStageError(WorkflowStageError):
    """Raised when constraint validation cannot complete."""


class ExplanationStageError(WorkflowStageError):
    """Raised when deterministic explanation generation fails."""


class RenderingStageError(WorkflowStageError):
    """Raised when renderable or renderer output generation fails."""


class PipelineExecutionError(Exception):
    """Raised when the configured pipeline itself is invalid."""

    def __init__(self, error: WorkflowErrorInfo) -> None:
        self.error = error
        super().__init__(error.message)
