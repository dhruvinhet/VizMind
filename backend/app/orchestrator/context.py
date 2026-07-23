"""Immutable state passed between workflow stages."""

from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.constraints.report import ValidationReport
from app.data.dataset import Dataset
from app.explanations.models import Explanation
from app.models.intent import IntentTensor
from app.orchestrator.models import (
    ExecutionMetadata,
    InternalWorkflowEvent,
    WorkflowErrorInfo,
    WorkflowStatus,
)
from app.planning.plan import VisualizationPlan
from app.planning.trace import SearchTrace
from app.rendering.adapter import RendererName
from app.rendering.specification import RenderableVisualization, RendererOutput

NonEmptyString = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class WorkflowContext(BaseModel):
    """Complete immutable state snapshot for one workflow execution."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    workflow_id: NonEmptyString
    dataset_path: Path
    user_query: NonEmptyString
    renderer_name: RendererName
    encoding: NonEmptyString = "utf-8"
    sheet_name: str | None = None
    dataset: Dataset | None = None
    intent_tensor: IntentTensor | None = None
    visualization_plan: VisualizationPlan | None = None
    planning_trace: SearchTrace | None = None
    validation_report: ValidationReport | None = None
    explanation: Explanation | None = None
    renderable_visualization: RenderableVisualization | None = None
    renderer_output: RendererOutput | None = None
    status: WorkflowStatus = WorkflowStatus.PENDING
    execution_metadata: ExecutionMetadata
    errors: tuple[WorkflowErrorInfo, ...] = Field(default_factory=tuple)
    events: tuple[InternalWorkflowEvent, ...] = Field(
        default_factory=tuple,
        exclude=True,
    )
