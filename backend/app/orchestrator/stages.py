"""Thin stage adapters over the completed VizMind services."""

import asyncio
from abc import ABC, abstractmethod
from typing import Protocol

from app.constraints.validator import ConstraintValidator
from app.data.analyzer import DatasetAnalyzer
from app.data.exceptions import DataIntelligenceError
from app.explanations.engine import ExplanationEngine
from app.models.intent import IntentTensor
from app.orchestrator.context import WorkflowContext
from app.orchestrator.exceptions import (
    DatasetStageError,
    ExplanationStageError,
    PlanningStageError,
    RenderingStageError,
    SemanticStageError,
    ValidationStageError,
    WorkflowStageError,
)
from app.orchestrator.models import StageName, WorkflowErrorInfo
from app.planning.planner import PlanningEngine
from app.rendering.exceptions import RendererError
from app.rendering.renderer import RenderingEngine
from app.services.field_resolution import FieldResolutionError, resolve_intent_fields
from app.services.intent_grounding import ground_intent_roles
from app.services.semantic_understanding import SemanticUnderstandingService


class SynchronousSemanticService(Protocol):
    """Synchronous orchestration port for semantic understanding."""

    def parse(
        self,
        query: str,
        *,
        allowed_fields: tuple[str, ...] | None = None,
    ) -> IntentTensor:
        """Return the existing semantic service output."""
        ...


class SemanticServiceBridge:
    """Run the frozen async semantic service to completion synchronously."""

    def __init__(self, service: SemanticUnderstandingService) -> None:
        self._service = service

    def parse(
        self,
        query: str,
        *,
        allowed_fields: tuple[str, ...] | None = None,
    ) -> IntentTensor:
        """Bridge one existing semantic coroutine without async orchestration."""
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return asyncio.run(
                self._service.parse(query, allowed_fields=allowed_fields)
            )
        raise RuntimeError("WorkflowEngine cannot run inside an active event loop")


class WorkflowStage(ABC):
    """Contract for one immutable synchronous workflow transition."""

    @property
    @abstractmethod
    def name(self) -> StageName:
        """Return the stage's canonical position identifier."""

    @abstractmethod
    def execute(self, context: WorkflowContext) -> WorkflowContext:
        """Invoke one existing service and return a new context."""


class DatasetStage(WorkflowStage):
    """Invoke DatasetAnalyzer and attach its canonical Dataset."""

    def __init__(self, analyzer: DatasetAnalyzer) -> None:
        self._analyzer = analyzer

    @property
    def name(self) -> StageName:
        return StageName.DATASET

    def execute(self, context: WorkflowContext) -> WorkflowContext:
        try:
            dataset = self._analyzer.analyze(
                context.dataset_path,
                encoding=context.encoding,
                sheet_name=context.sheet_name,
            )
        except Exception as error:
            raise _stage_exception(
                DatasetStageError,
                self.name,
                "dataset_stage_failed",
                error,
            ) from error
        return context.model_copy(update={"dataset": dataset})


class SemanticStage(WorkflowStage):
    """Invoke semantic understanding for the existing natural-language query."""

    def __init__(self, service: SynchronousSemanticService) -> None:
        self._service = service

    @property
    def name(self) -> StageName:
        return StageName.SEMANTIC

    def execute(self, context: WorkflowContext) -> WorkflowContext:
        try:
            if context.dataset is None:
                raise ValueError("Dataset stage did not produce a Dataset")
            intent = self._service.parse(
                context.user_query,
                allowed_fields=context.dataset.raw_dataframe.columns,
            )
            intent = resolve_intent_fields(
                intent,
                context.dataset.raw_dataframe.columns,
            )
            intent = ground_intent_roles(intent, context.dataset)
        except Exception as error:
            raise _stage_exception(
                SemanticStageError,
                self.name,
                "semantic_stage_failed",
                error,
            ) from error
        return context.model_copy(update={"intent_tensor": intent})


class PlanningStage(WorkflowStage):
    """Invoke PlanningEngine with the previously produced intent."""

    def __init__(self, engine: PlanningEngine) -> None:
        self._engine = engine

    @property
    def name(self) -> StageName:
        return StageName.PLANNING

    def execute(self, context: WorkflowContext) -> WorkflowContext:
        try:
            if context.intent_tensor is None:
                raise ValueError("Semantic stage did not produce an IntentTensor")
            plan, trace = self._engine.plan(context.intent_tensor, context.dataset)
        except Exception as error:
            raise _stage_exception(
                PlanningStageError,
                self.name,
                "planning_stage_failed",
                error,
            ) from error
        return context.model_copy(
            update={"visualization_plan": plan, "planning_trace": trace}
        )


class ValidationStage(WorkflowStage):
    """Invoke ConstraintValidator with the existing visualization plan."""

    def __init__(self, validator: ConstraintValidator) -> None:
        self._validator = validator

    @property
    def name(self) -> StageName:
        return StageName.VALIDATION

    def execute(self, context: WorkflowContext) -> WorkflowContext:
        try:
            if context.visualization_plan is None:
                raise ValueError("Planning stage did not produce a VisualizationPlan")
            if context.dataset is None:
                raise ValueError("Dataset stage did not produce a Dataset")
            report = self._validator.validate(
                context.visualization_plan,
                context.dataset,
            )
        except Exception as error:
            raise _stage_exception(
                ValidationStageError,
                self.name,
                "validation_stage_failed",
                error,
            ) from error
        return context.model_copy(update={"validation_report": report})


class ExplanationStage(WorkflowStage):
    """Invoke ExplanationEngine with existing symbolic stage outputs."""

    def __init__(self, engine: ExplanationEngine) -> None:
        self._engine = engine

    @property
    def name(self) -> StageName:
        return StageName.EXPLANATION

    def execute(self, context: WorkflowContext) -> WorkflowContext:
        try:
            if (
                context.intent_tensor is None
                or context.visualization_plan is None
                or context.planning_trace is None
                or context.validation_report is None
            ):
                raise ValueError("Explanation stage inputs are incomplete")
            explanation = self._engine.explain(
                context.intent_tensor,
                context.visualization_plan,
                context.planning_trace,
                context.validation_report,
            )
        except Exception as error:
            raise _stage_exception(
                ExplanationStageError,
                self.name,
                "explanation_stage_failed",
                error,
            ) from error
        return context.model_copy(update={"explanation": explanation})


class RenderingStage(WorkflowStage):
    """Invoke RenderingEngine using the configured renderer registry name."""

    def __init__(self, engine: RenderingEngine) -> None:
        self._engine = engine

    @property
    def name(self) -> StageName:
        return StageName.RENDERING

    def execute(self, context: WorkflowContext) -> WorkflowContext:
        try:
            if context.visualization_plan is None:
                raise ValueError("Planning stage did not produce a VisualizationPlan")
            if context.validation_report is None:
                raise ValueError("Validation stage did not produce a ValidationReport")
            if not context.validation_report.is_valid:
                raise ValueError("Invalid visualization plans cannot be rendered")
            if context.dataset is None:
                raise ValueError("Dataset stage did not produce a Dataset")
            referenced_fields = {
                encoding.field
                for encoding in (
                    context.visualization_plan.x_encoding,
                    context.visualization_plan.y_encoding,
                    context.visualization_plan.color_encoding,
                    context.visualization_plan.size_encoding,
                    context.visualization_plan.facet_encoding,
                )
                if encoding is not None
            }
            referenced_fields.update(
                item.measure for item in context.visualization_plan.aggregation_plan
            )
            referenced_fields.update(
                item.field for item in context.visualization_plan.filters
            )
            referenced_fields.update(
                item.field for item in context.visualization_plan.sorting
            )
            available_fields = set(context.dataset.raw_dataframe.columns)
            unknown_fields = tuple(sorted(referenced_fields - available_fields))
            if unknown_fields:
                raise ValueError(
                    "Rendering plan references unknown fields: "
                    + ", ".join(unknown_fields)
                )
            renderable = self._engine.map_plan(context.visualization_plan)
            output = self._engine.render_visualization(
                renderable,
                context.renderer_name,
            )
            alternatives = self._engine.render_alternatives(
                context.visualization_plan,
                context.renderer_name,
            )
            output = output.model_copy(update={"alternatives": alternatives})
        except Exception as error:
            raise _stage_exception(
                RenderingStageError,
                self.name,
                "rendering_stage_failed",
                error,
            ) from error
        return context.model_copy(
            update={
                "renderable_visualization": renderable,
                "renderer_output": output,
            }
        )


def _stage_exception(
    exception_type: type[WorkflowStageError],
    stage: StageName,
    code: str,
    error: Exception,
) -> WorkflowStageError:
    details: tuple[str, ...] = ()
    if isinstance(error, DataIntelligenceError):
        details = tuple(issue.code for issue in error.issues)
    elif isinstance(error, RendererError):
        details = tuple(issue.code for issue in error.issues)
    elif isinstance(error, FieldResolutionError):
        details = error.fields
    return exception_type(
        WorkflowErrorInfo(
            code=code,
            message=str(error) or f"{stage.value} stage failed",
            stage=stage,
            exception_type=type(error).__name__,
            details=details,
        )
    )
