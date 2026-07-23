"""Deterministic, JSON-safe serializers for completed framework models."""

from collections.abc import Mapping, Sequence
from typing import cast

from pydantic import JsonValue

from app.constraints.report import ValidationReport
from app.data.dataset import Dataset
from app.explanations.models import Explanation
from app.models.intent import IntentTensor
from app.orchestrator.context import WorkflowContext
from app.planning.plan import VisualizationPlan
from app.rendering.specification import RenderableVisualization, RendererOutput


def serialize_dataset(dataset: Dataset) -> dict[str, JsonValue]:
    """Serialize a canonical Dataset with public aliases."""
    return _model_payload(dataset.model_dump(mode="json", by_alias=True))


def serialize_intent(intent: IntentTensor) -> dict[str, JsonValue]:
    """Serialize one semantic IntentTensor."""
    return _model_payload(intent.model_dump(mode="json"))


def serialize_visualization_plan(
    plan: VisualizationPlan,
) -> dict[str, JsonValue]:
    """Serialize one symbolic VisualizationPlan."""
    return _model_payload(plan.model_dump(mode="json"))


def serialize_validation_report(
    report: ValidationReport,
) -> dict[str, JsonValue]:
    """Serialize one constraint ValidationReport."""
    return _model_payload(report.model_dump(mode="json"))


def serialize_explanation(explanation: Explanation) -> dict[str, JsonValue]:
    """Serialize one deterministic Explanation."""
    return _model_payload(explanation.model_dump(mode="json"))


def serialize_renderable(
    visualization: RenderableVisualization,
) -> dict[str, JsonValue]:
    """Serialize one renderer-neutral visualization."""
    return _model_payload(visualization.model_dump(mode="json"))


def serialize_renderer_output(output: RendererOutput) -> dict[str, JsonValue]:
    """Serialize one renderer-specific output specification."""
    return _model_payload(output.model_dump(mode="json"))


def serialize_workflow_context(
    context: WorkflowContext,
) -> dict[str, JsonValue]:
    """Serialize a workflow without internal events, paths, or raw exceptions."""
    payload = context.model_dump(
        mode="json",
        by_alias=True,
        exclude={"dataset_path", "events", "errors"},
    )
    payload["errors"] = [
        {
            "code": error.code,
            "message": _safe_workflow_message(error.stage.value),
            "stage": error.stage.value,
            "details": list(error.details),
        }
        for error in context.errors
    ]
    if context.dataset is not None:
        payload["dataset"] = serialize_dataset(context.dataset)
    if context.intent_tensor is not None:
        payload["intent_tensor"] = serialize_intent(context.intent_tensor)
    if context.visualization_plan is not None:
        payload["visualization_plan"] = serialize_visualization_plan(
            context.visualization_plan
        )
    if context.validation_report is not None:
        payload["validation_report"] = serialize_validation_report(
            context.validation_report
        )
    if context.explanation is not None:
        payload["explanation"] = serialize_explanation(context.explanation)
    if context.renderable_visualization is not None:
        payload["renderable_visualization"] = serialize_renderable(
            context.renderable_visualization
        )
    if context.renderer_output is not None:
        payload["renderer_output"] = serialize_renderer_output(context.renderer_output)
    return _model_payload(payload)


def _safe_workflow_message(stage: str) -> str:
    return f"The {stage} stage could not complete"


def _model_payload(payload: Mapping[str, object]) -> dict[str, JsonValue]:
    canonical = _canonicalize(payload)
    return cast(dict[str, JsonValue], canonical)


def _canonicalize(value: object) -> JsonValue:
    if isinstance(value, Mapping):
        return {
            str(key): _canonicalize(item)
            for key, item in sorted(value.items(), key=lambda pair: str(pair[0]))
        }
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        return [_canonicalize(item) for item in value]
    return cast(JsonValue, value)
