"""Sequential end-to-end workflow orchestration tests."""

import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, cast

import pytest
from pydantic import ValidationError

from app.data.analyzer import DatasetAnalyzer
from app.models.intent import IntentTensor
from app.orchestrator import StageName, WorkflowEngine, WorkflowStatus
from app.orchestrator.context import WorkflowContext
from app.orchestrator.exceptions import PipelineExecutionError
from app.orchestrator.models import STAGE_ORDER, ExecutionMetadata
from app.orchestrator.pipeline import WorkflowPipeline
from app.orchestrator.stages import DatasetStage, SemanticStage
from app.rendering.adapter import RendererName
from app.services.intent_parser import IntentTensorParser
from app.services.semantic_understanding import SemanticUnderstandingService
from tests.mock_provider import MockProvider

SEMANTIC_RESPONSE = """
{
  "task": "comparison",
  "measures": ["sales"],
  "dimensions": ["region"],
  "filters": [],
  "aggregations": [{"measure": "sales", "function": "sum"}],
  "sorting": [{"field": "sales", "direction": "descending"}],
  "chart_preferences": ["bar"],
  "confidence": 0.95,
  "ambiguity_detected": false,
  "reasoning": "Compare total sales across regions."
}
"""


class FailingSemanticService:
    """Synchronous semantic port that exposes a predictable stage failure."""

    def parse(
        self,
        query: str,
        *,
        allowed_fields: tuple[str, ...] | None = None,
    ) -> IntentTensor:
        del allowed_fields
        raise RuntimeError(f"semantic unavailable for: {query}")


class StaticSemanticService:
    """Return one explicit intent through the schema-aware sync port."""

    def __init__(self, intent: IntentTensor) -> None:
        self._intent = intent

    def parse(
        self,
        query: str,
        *,
        allowed_fields: tuple[str, ...] | None = None,
    ) -> IntentTensor:
        del query, allowed_fields
        return self._intent


def _source(tmp_path: Path) -> Path:
    source = tmp_path / "sales.csv"
    source.write_text(
        "region,sales\nEMEA,120\nAPAC,90\nAMER,110\n",
        encoding="utf-8",
    )
    return source


def _semantic_service() -> SemanticUnderstandingService:
    return SemanticUnderstandingService(
        provider=MockProvider(SEMANTIC_RESPONSE),
        parser=IntentTensorParser(),
        logger=logging.getLogger("test.orchestrator.semantic"),
    )


def test_successful_end_to_end_workflow(tmp_path: Path) -> None:
    """The public engine coordinates every completed module exactly once."""
    context = WorkflowEngine(_semantic_service()).execute(
        _source(tmp_path),
        "Show total sales by region.",
    )

    assert context.status is WorkflowStatus.COMPLETED
    assert context.dataset is not None
    assert context.intent_tensor is not None
    assert context.visualization_plan is not None
    assert context.validation_report is not None
    assert context.explanation is not None
    assert context.renderable_visualization is not None
    assert context.renderer_output is not None
    assert context.visualization_plan.recommended_chart.value == "bar"
    assert context.validation_report.is_valid is True
    specification = cast(dict[str, Any], context.renderer_output.specification)
    assert specification["mark"] == {"type": "bar"}
    assert context.errors == ()


def test_workflow_reconciles_aggregation_language_with_dataset_columns(
    tmp_path: Path,
) -> None:
    """A provider cannot turn aggregation language into a nonexistent field."""
    response = """
    {
      "task": "compare",
      "measures": ["total sales"],
      "dimensions": ["region"],
      "aggregations": [{"measure": "total sales", "function": "sum"}],
      "chart_preferences": ["bar chart"],
      "confidence": 1.0
    }
    """
    service = SemanticUnderstandingService(
        provider=MockProvider(response),
        parser=IntentTensorParser(),
        logger=logging.getLogger("test.orchestrator.semantic.field-resolution"),
    )

    context = WorkflowEngine(service).execute(
        _source(tmp_path),
        "Compare total sales by region using a bar chart.",
    )

    assert context.intent_tensor is not None
    assert context.visualization_plan is not None
    assert context.intent_tensor.measures == ["sales"]
    assert context.visualization_plan.y_encoding is not None
    assert context.visualization_plan.y_encoding.field == "sales"
    assert context.renderer_output is not None
    specification = cast(dict[str, Any], context.renderer_output.specification)
    assert specification["encoding"]["y"]["field"] == "sales"


def test_hallucinated_fields_fail_before_planning(tmp_path: Path) -> None:
    """Unknown semantic fields can never produce a plan or renderer output."""
    intent = IntentTensor(
        original_query="Show ghost revenue by ghost region.",
        task="comparison",
        measures=["GhostRevenue"],
        dimensions=["GhostRegion"],
        confidence=1.0,
    )

    context = WorkflowEngine(StaticSemanticService(intent)).execute(
        _source(tmp_path),
        intent.original_query,
    )

    assert context.status is WorkflowStatus.FAILED
    assert context.execution_metadata.failed_stage is StageName.SEMANTIC
    assert context.visualization_plan is None
    assert context.renderer_output is None
    assert context.errors[0].exception_type == "FieldResolutionError"
    assert context.errors[0].details == ("GhostRevenue",)


def test_invalid_dataset_grounded_plan_is_explained_but_never_rendered(
    tmp_path: Path,
) -> None:
    """Authoritative validation blocks renderer execution and completion."""
    intent = IntentTensor(
        original_query="Compare region by sales.",
        task="comparison",
        measures=["region"],
        dimensions=["sales"],
        chart_preferences=["bar"],
        confidence=1.0,
    )

    context = WorkflowEngine(StaticSemanticService(intent)).execute(
        _source(tmp_path),
        intent.original_query,
    )

    assert context.status is WorkflowStatus.FAILED
    assert context.validation_report is not None
    assert context.validation_report.is_valid is False
    assert context.explanation is not None
    assert context.renderable_visualization is None
    assert context.renderer_output is None
    assert context.execution_metadata.failed_stage is StageName.VALIDATION
    assert StageName.RENDERING not in context.execution_metadata.completed_stages
    assert context.errors[0].code == "validation_blocked"


def test_categorical_frequency_question_is_grounded_and_rendered(
    tmp_path: Path,
) -> None:
    """Provider role mistakes become a counted categorical comparison."""
    source = tmp_path / "farms.csv"
    source.write_text(
        "farm_id,region,crop_type\n"
        "F1,North,Wheat\n"
        "F2,North,Rice\n"
        "F3,South,Wheat\n",
        encoding="utf-8",
    )
    intent = IntentTensor(
        original_query="In which region what crop type is more?",
        task="comparison",
        dimensions=["region"],
        measures=["crop_type"],
        chart_preferences=["bar"],
        confidence=1.0,
    )

    context = WorkflowEngine(StaticSemanticService(intent)).execute(
        source,
        intent.original_query,
    )

    assert context.status is WorkflowStatus.COMPLETED
    assert context.intent_tensor is not None
    assert context.intent_tensor.dimensions == ["region", "crop_type"]
    assert context.intent_tensor.aggregations[0].function == "count"
    assert context.validation_report is not None
    assert context.validation_report.is_valid is True
    assert context.renderer_output is not None
    specification = cast(dict[str, Any], context.renderer_output.specification)
    assert specification["encoding"]["y"]["aggregate"] == "count"


def test_stage_execution_order_is_observable_through_internal_events(
    tmp_path: Path,
) -> None:
    """Started and completed events prove strict canonical stage ordering."""
    engine = WorkflowEngine(_semantic_service())
    context = engine.execute(_source(tmp_path), "Show total sales by region.")

    started = tuple(
        event.stage
        for event in context.events
        if getattr(event, "event_type", None) == "stage_started"
    )
    completed = tuple(
        event.stage
        for event in context.events
        if getattr(event, "event_type", None) == "stage_completed"
    )

    assert engine.pipeline.stage_names == STAGE_ORDER
    assert started == STAGE_ORDER
    assert completed == STAGE_ORDER
    assert context.events[0].event_type == "workflow_started"
    assert context.events[-1].event_type == "workflow_completed"
    assert "events" not in context.model_dump()


def test_failure_stops_pipeline_and_preserves_structured_error(tmp_path: Path) -> None:
    """An unrecoverable semantic failure prevents every later stage."""
    context = WorkflowEngine(FailingSemanticService()).execute(
        _source(tmp_path),
        "Show total sales by region.",
    )

    assert context.status is WorkflowStatus.FAILED
    assert context.dataset is not None
    assert context.intent_tensor is None
    assert context.visualization_plan is None
    assert context.renderer_output is None
    assert context.execution_metadata.completed_stages == (StageName.DATASET,)
    assert context.execution_metadata.failed_stage is StageName.SEMANTIC
    assert len(context.errors) == 1
    assert context.errors[0].code == "semantic_stage_failed"
    assert context.errors[0].stage is StageName.SEMANTIC
    assert context.errors[0].exception_type == "RuntimeError"
    assert context.events[-1].event_type == "stage_failed"


def test_dataset_failure_retains_underlying_structured_issue(tmp_path: Path) -> None:
    """Stage errors preserve stable issue codes emitted by frozen modules."""
    missing = tmp_path / "missing.csv"

    context = WorkflowEngine(_semantic_service()).execute(missing, "Show sales.")

    assert context.status is WorkflowStatus.FAILED
    assert context.execution_metadata.completed_stages == ()
    assert context.execution_metadata.failed_stage is StageName.DATASET
    assert context.errors[0].code == "dataset_stage_failed"
    assert context.errors[0].details == ("source_not_found",)


def test_workflow_context_is_immutable_and_each_stage_returns_a_copy(
    tmp_path: Path,
) -> None:
    """Frozen context snapshots reject mutation and preserve prior stage state."""
    engine = WorkflowEngine(_semantic_service())
    final = engine.execute(_source(tmp_path), "Show total sales by region.")

    with pytest.raises(ValidationError):
        final.status = WorkflowStatus.FAILED  # type: ignore[misc]

    initial = WorkflowContext(
        workflow_id="wf-immutable",
        dataset_path=final.dataset_path,
        user_query=final.user_query,
        renderer_name=RendererName.VEGA_LITE,
        status=WorkflowStatus.RUNNING,
        execution_metadata=ExecutionMetadata(
            workflow_id="wf-immutable",
            framework_version="test",
        ),
    )
    after_dataset = DatasetStage(DatasetAnalyzer()).execute(initial)
    assert after_dataset is not initial
    assert initial.dataset is None
    assert after_dataset.dataset is not None


def test_workflow_metadata_tracks_timing_and_stage_progress(tmp_path: Path) -> None:
    """Injected clocks make timing metadata exact without affecting outputs."""
    base = datetime(2026, 7, 23, 10, 0, tzinfo=UTC)
    timestamps = iter(base + timedelta(seconds=index) for index in range(20))
    timer_values = iter((10.0, 10.125))

    context = WorkflowEngine(
        _semantic_service(),
        clock=lambda: next(timestamps),
        timer=lambda: next(timer_values),
        framework_version="0.8.0-test",
    ).execute(_source(tmp_path), "Show total sales by region.")

    metadata = context.execution_metadata
    assert metadata.workflow_id == context.workflow_id
    assert metadata.started_at == base
    assert metadata.completed_at == base + timedelta(seconds=13)
    assert metadata.duration_ms == 125.0
    assert metadata.completed_stages == STAGE_ORDER
    assert metadata.failed_stage is None
    assert metadata.framework_version == "0.8.0-test"


def test_pipeline_rejects_noncanonical_stage_order() -> None:
    """Pipeline construction prevents modules from being called out of order."""
    with pytest.raises(PipelineExecutionError) as error:
        WorkflowPipeline(
            (
                SemanticStage(FailingSemanticService()),
                DatasetStage(DatasetAnalyzer()),
            )
        )

    assert error.value.error.code == "invalid_stage_order"


def test_repeated_execution_has_identical_domain_outputs(tmp_path: Path) -> None:
    """Timestamps and duration are the only expected execution differences."""
    source = _source(tmp_path)
    engine = WorkflowEngine(_semantic_service())

    first = engine.execute(source, "Show total sales by region.")
    second = engine.execute(source, "Show total sales by region.")

    assert first.workflow_id != second.workflow_id
    assert first.dataset == second.dataset
    assert first.intent_tensor == second.intent_tensor
    assert first.visualization_plan == second.visualization_plan
    assert first.validation_report == second.validation_report
    assert first.explanation == second.explanation
    assert first.renderable_visualization == second.renderable_visualization
    assert first.renderer_output == second.renderer_output
    assert (
        first.execution_metadata.completed_stages
        == second.execution_metadata.completed_stages
        == STAGE_ORDER
    )
