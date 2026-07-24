"""Public entry point for complete VizMind workflow execution."""

from pathlib import Path

from app.constraints.validator import ConstraintValidator
from app.data.analyzer import DatasetAnalyzer
from app.explanations.engine import ExplanationEngine
from app.orchestrator.context import WorkflowContext
from app.orchestrator.pipeline import Clock, Timer, WorkflowPipeline, pending_metadata
from app.orchestrator.stages import (
    DatasetStage,
    ExplanationStage,
    PlanningStage,
    RenderingStage,
    SemanticServiceBridge,
    SemanticStage,
    SynchronousSemanticService,
    ValidationStage,
)
from app.orchestrator.workflow import create_workflow_id
from app.planning.planner import PlanningEngine
from app.rendering.adapter import RendererName
from app.rendering.renderer import RenderingEngine
from app.services.semantic_understanding import SemanticUnderstandingService


class WorkflowEngine:
    """Compose and execute the complete sequential VizMind workflow."""

    def __init__(
        self,
        semantic_service: SemanticUnderstandingService | SynchronousSemanticService,
        *,
        dataset_analyzer: DatasetAnalyzer | None = None,
        planning_engine: PlanningEngine | None = None,
        constraint_validator: ConstraintValidator | None = None,
        explanation_engine: ExplanationEngine | None = None,
        rendering_engine: RenderingEngine | None = None,
        renderer_name: RendererName = RendererName.VEGA_LITE,
        framework_version: str = "1.0.0",
        clock: Clock | None = None,
        timer: Timer | None = None,
    ) -> None:
        semantic_executor: SynchronousSemanticService
        if isinstance(semantic_service, SemanticUnderstandingService):
            semantic_executor = SemanticServiceBridge(semantic_service)
        else:
            semantic_executor = semantic_service
        self._renderer_name = renderer_name
        self._framework_version = framework_version
        self._pipeline = WorkflowPipeline(
            (
                DatasetStage(dataset_analyzer or DatasetAnalyzer()),
                SemanticStage(semantic_executor),
                PlanningStage(planning_engine or PlanningEngine()),
                ValidationStage(constraint_validator or ConstraintValidator()),
                ExplanationStage(explanation_engine or ExplanationEngine()),
                RenderingStage(rendering_engine or RenderingEngine()),
            ),
            clock=clock,
            timer=timer,
        )

    @property
    def pipeline(self) -> WorkflowPipeline:
        """Expose the immutable pipeline configuration for inspection."""
        return self._pipeline

    def execute(
        self,
        dataset_path: str | Path,
        user_query: str,
        *,
        encoding: str = "utf-8",
        sheet_name: str | None = None,
    ) -> WorkflowContext:
        """Run the only end-to-end workflow entry point."""
        workflow_id = create_workflow_id(
            dataset_path,
            user_query,
            self._renderer_name,
            self._framework_version,
        )
        initial = WorkflowContext(
            workflow_id=workflow_id,
            dataset_path=Path(dataset_path),
            user_query=user_query,
            renderer_name=self._renderer_name,
            encoding=encoding,
            sheet_name=sheet_name,
            execution_metadata=pending_metadata(
                workflow_id,
                self._framework_version,
            ),
        )
        return self._pipeline.execute(initial)
