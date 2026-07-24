"""Benchmark coordination through public WorkflowEngine and connector APIs."""

import hashlib
import json
from collections.abc import Callable, Iterable
from typing import Any

from app.connectors.base import DataConnector
from app.data.dataset import Dataset
from app.evaluation.benchmark import Measurement, measure
from app.evaluation.metrics import (
    constraint_satisfaction,
    explanation_completeness,
    repeatability_score,
    visualization_is_valid,
)
from app.evaluation.models import BenchmarkResult, BenchmarkScenario
from app.orchestrator.context import WorkflowContext
from app.orchestrator.engine import WorkflowEngine
from app.orchestrator.models import WorkflowStatus

type ConnectorFactory = Callable[[], DataConnector[Any]]


class BenchmarkRunner:
    """Execute repeated scenarios without instrumenting framework internals."""

    def __init__(self, workflow_engine: WorkflowEngine) -> None:
        self._workflow_engine = workflow_engine

    def run_scenario(
        self,
        scenario: BenchmarkScenario,
        connector_factory: ConnectorFactory,
    ) -> tuple[BenchmarkResult, ...]:
        provisional: list[BenchmarkResult] = []
        for iteration in range(1, scenario.iterations + 1):
            provisional.append(
                self._run_iteration(scenario, connector_factory, iteration)
            )
        score = repeatability_score(
            tuple(result.output_fingerprint for result in provisional)
        )
        return tuple(
            result.model_copy(update={"repeatability_score": score})
            for result in provisional
        )

    def run(
        self,
        scenarios: Iterable[tuple[BenchmarkScenario, ConnectorFactory]],
    ) -> tuple[BenchmarkResult, ...]:
        results: list[BenchmarkResult] = []
        for scenario, connector_factory in scenarios:
            results.extend(self.run_scenario(scenario, connector_factory))
        return tuple(results)

    def _run_iteration(
        self,
        scenario: BenchmarkScenario,
        connector_factory: ConnectorFactory,
        iteration: int,
    ) -> BenchmarkResult:
        errors: list[str] = []
        dataset_measurement: Measurement[Dataset] | None = None
        workflow_measurement: Measurement[WorkflowContext] | None = None
        try:
            connector = connector_factory()
            dataset_measurement = measure(lambda: _load_connector(connector))
        except Exception as error:
            errors.append(f"connector:{type(error).__name__}")

        dataset_loading_success = bool(
            dataset_measurement is not None
            and dataset_measurement.value.row_count == scenario.dataset.row_count
            and dataset_measurement.value.column_count == scenario.dataset.column_count
        )
        if dataset_measurement is not None and not dataset_loading_success:
            errors.append("connector:dataset_shape_mismatch")

        context: WorkflowContext | None = None
        if dataset_measurement is not None:
            try:
                workflow_measurement = measure(
                    lambda: self._workflow_engine.execute(
                        scenario.dataset.path, scenario.query
                    )
                )
                context = workflow_measurement.value
                errors.extend(f"workflow:{item.code}" for item in context.errors)
            except Exception as error:
                errors.append(f"workflow:{type(error).__name__}")

        workflow_success = bool(
            context is not None and context.status is WorkflowStatus.COMPLETED
        )
        visual_valid = visualization_is_valid(context) if context else False
        explanation_score = explanation_completeness(context) if context else 0.0
        constraint_score = constraint_satisfaction(context) if context else 0.0
        connector_success = dataset_measurement is not None
        success = bool(
            connector_success
            and dataset_loading_success
            and workflow_success
            and visual_valid
        )
        fingerprint = _workflow_fingerprint(context) if context else None
        return BenchmarkResult(
            benchmark_id=_benchmark_id(scenario, iteration),
            scenario=scenario.name,
            iteration=iteration,
            dataset=scenario.dataset,
            connector=scenario.connector,
            workflow_duration_ms=(
                workflow_measurement.duration_ms if workflow_measurement else 0.0
            ),
            dataset_duration_ms=(
                dataset_measurement.duration_ms if dataset_measurement else 0.0
            ),
            planning_duration_ms=None,
            validation_duration_ms=None,
            render_duration_ms=None,
            peak_memory_mb=max(
                dataset_measurement.peak_memory_mb if dataset_measurement else 0.0,
                workflow_measurement.peak_memory_mb if workflow_measurement else 0.0,
            ),
            cpu_time_ms=round(
                (dataset_measurement.cpu_time_ms if dataset_measurement else 0.0)
                + (workflow_measurement.cpu_time_ms if workflow_measurement else 0.0),
                6,
            ),
            workflow_success=workflow_success,
            dataset_loading_success=dataset_loading_success,
            connector_success=connector_success,
            visualization_validity=visual_valid,
            explanation_completeness=explanation_score,
            constraint_satisfaction=constraint_score,
            success=success,
            errors=tuple(errors),
            repeatability_score=0.0,
            output_fingerprint=fingerprint,
        )


def _load_connector(connector: DataConnector[Any]) -> Dataset:
    connector.validate()
    connector.connect()
    try:
        return connector.load()
    finally:
        connector.disconnect()


def _benchmark_id(scenario: BenchmarkScenario, iteration: int) -> str:
    material = "\x1f".join(
        (
            scenario.name,
            scenario.dataset.checksum,
            scenario.connector,
            str(iteration),
        )
    ).encode("utf-8")
    return f"bench_{hashlib.sha256(material).hexdigest()[:24]}"


def _workflow_fingerprint(context: WorkflowContext) -> str:
    payload = context.model_dump(
        mode="json",
        exclude={"events", "execution_metadata", "dataset_path", "workflow_id"},
    )
    serialized = json.dumps(
        payload,
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    )
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()
