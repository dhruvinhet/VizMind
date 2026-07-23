"""Sprint 14 deterministic evaluation and research benchmark tests."""

import csv
import json
import logging
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.connectors.csv import CSVConnector
from app.connectors.models import CSVConnection
from app.evaluation import (
    BenchmarkReportBuilder,
    BenchmarkResult,
    BenchmarkRunner,
    BenchmarkScenario,
    CSVExporter,
    JSONExporter,
    MarkdownExporter,
    ScenarioDatasetFactory,
    ScenarioDefinition,
    benchmark_scenario_library,
    benchmark_summary,
    metric_statistics,
    repeatability_score,
)
from app.evaluation.runner import ConnectorFactory
from app.evaluation.scenarios import DatasetProfile
from app.evaluation.visualization import metric_series
from app.orchestrator.engine import WorkflowEngine
from app.services.intent_parser import IntentTensorParser
from app.services.semantic_understanding import SemanticUnderstandingService
from tests.mock_provider import MockProvider

SEMANTIC_RESPONSE = """
{
  "task": "comparison",
  "measures": ["value"],
  "dimensions": ["category"],
  "filters": [],
  "aggregations": [{"measure": "value", "function": "sum"}],
  "sorting": [{"field": "value", "direction": "descending"}],
  "chart_preferences": ["bar"],
  "confidence": 0.95,
  "ambiguity_detected": false,
  "reasoning": "Compare total value across categories."
}
"""


def _engine() -> WorkflowEngine:
    service = SemanticUnderstandingService(
        provider=MockProvider(SEMANTIC_RESPONSE),
        parser=IntentTensorParser(),
        logger=logging.getLogger("tests.evaluation.semantic"),
    )
    return WorkflowEngine(service, framework_version="0.14.0-test")


def _scenario(tmp_path: Path, *, iterations: int = 2) -> BenchmarkScenario:
    definition = ScenarioDefinition(
        name="evaluation_small",
        description="Small end-to-end evaluation fixture.",
        profile=DatasetProfile.SMALL,
        rows=24,
        columns=4,
        query="Compare total value by category.",
        iterations=iterations,
    )
    return ScenarioDatasetFactory().materialize(definition, tmp_path)


def _run(tmp_path: Path) -> tuple[BenchmarkResult, ...]:
    scenario = _scenario(tmp_path)

    def connector_factory() -> CSVConnector:
        return CSVConnector(CSVConnection(path=scenario.dataset.path))

    factory: ConnectorFactory = connector_factory
    return BenchmarkRunner(_engine()).run_scenario(scenario, factory)


def test_scenario_library_covers_every_required_profile() -> None:
    scenarios = benchmark_scenario_library()

    assert tuple(item.profile for item in scenarios) == tuple(DatasetProfile)
    assert all(item.iterations >= 2 for item in scenarios)
    assert {item.name for item in scenarios} == {
        "small_dataset",
        "medium_dataset",
        "large_dataset",
        "wide_dataset",
        "high_cardinality",
        "time_series",
        "mixed_types",
        "missing_value_heavy",
    }


def test_synthetic_datasets_are_deterministic_for_all_profiles(
    tmp_path: Path,
) -> None:
    factory = ScenarioDatasetFactory()
    for definition in benchmark_scenario_library():
        first = factory.materialize(definition, tmp_path)
        first_bytes = first.dataset.path.read_bytes()
        second = factory.materialize(definition, tmp_path)

        assert second.dataset.checksum == first.dataset.checksum
        assert second.dataset.path.read_bytes() == first_bytes
        assert second.dataset.row_count == definition.rows
        assert second.dataset.column_count >= 4


def test_metric_statistics_and_repeatability_scoring() -> None:
    statistics = metric_statistics((4.0, 1.0, 3.0, 2.0))

    assert statistics.minimum == 1.0
    assert statistics.maximum == 4.0
    assert statistics.mean == 2.5
    assert statistics.median == 2.5
    assert statistics.p95 == 4.0
    assert repeatability_score(("a", "a", "b", None)) == 0.5
    assert repeatability_score((None, None)) == 0.0


def test_benchmark_runner_executes_public_connector_and_workflow(
    tmp_path: Path,
) -> None:
    results = _run(tmp_path)

    assert len(results) == 2
    assert all(result.connector_success for result in results)
    assert all(result.dataset_loading_success for result in results)
    assert all(result.workflow_success for result in results)
    assert all(result.visualization_validity for result in results)
    assert all(result.success for result in results)
    assert all(result.explanation_completeness == 1.0 for result in results)
    assert all(result.workflow_duration_ms >= 0.0 for result in results)
    assert all(result.dataset_duration_ms >= 0.0 for result in results)
    assert all(result.peak_memory_mb >= 0.0 for result in results)
    assert all(result.cpu_time_ms >= 0.0 for result in results)
    assert all(result.repeatability_score == 1.0 for result in results)
    assert results[0].output_fingerprint == results[1].output_fingerprint
    assert results[0].benchmark_id != results[1].benchmark_id
    assert results[0].planning_duration_ms is None


def test_benchmark_result_is_immutable(tmp_path: Path) -> None:
    result = _run(tmp_path)[0]
    attribute = "success"

    with pytest.raises(ValidationError):
        setattr(result, attribute, False)


def test_summary_statistics_include_correctness_metrics(tmp_path: Path) -> None:
    results = _run(tmp_path)
    summary = benchmark_summary(results)

    assert summary.total_runs == 2
    assert summary.successful_runs == 2
    assert summary.workflow_success_rate == 1.0
    assert summary.visualization_validity_rate == 1.0
    assert summary.average_explanation_completeness == 1.0
    assert summary.average_repeatability_score == 1.0
    assert summary.workflow_duration_ms.count == 2


def test_report_generation_is_deterministic_and_sorted(tmp_path: Path) -> None:
    results = tuple(reversed(_run(tmp_path)))
    builder = BenchmarkReportBuilder()
    first = builder.build(results, framework_version="0.14.0-test")
    second = builder.build(results, framework_version="0.14.0-test")

    assert first == second
    assert first.report_id == second.report_id
    assert tuple(result.iteration for result in first.results) == (1, 2)
    assert first.scenario_summaries["evaluation_small"].total_runs == 2


def test_json_exporter_contains_summary_and_run_details(tmp_path: Path) -> None:
    report = BenchmarkReportBuilder().build(
        _run(tmp_path), framework_version="0.14.0-test"
    )
    exporter = JSONExporter()
    first = exporter.export(report)

    assert first == exporter.export(report)
    payload = json.loads(first)
    assert payload["summary"]["total_runs"] == 2
    assert len(payload["results"]) == 2
    assert first.endswith("\n")


def test_csv_exporter_contains_summary_and_per_run_rows(tmp_path: Path) -> None:
    report = BenchmarkReportBuilder().build(
        _run(tmp_path), framework_version="0.14.0-test"
    )
    exported = CSVExporter().export(report)
    rows = tuple(csv.DictReader(exported.splitlines()))

    assert rows[0]["record_type"] == "overall_summary"
    assert rows[1]["record_type"] == "scenario_summary"
    assert tuple(row["record_type"] for row in rows[2:]) == ("run", "run")
    assert rows[2]["scenario"] == "evaluation_small"


def test_markdown_exporter_contains_summary_and_run_tables(tmp_path: Path) -> None:
    report = BenchmarkReportBuilder().build(
        _run(tmp_path), framework_version="0.14.0-test"
    )
    exported = MarkdownExporter().export(report)

    assert "# VizMind Benchmark Report" in exported
    assert "## Summary" in exported
    assert "## Runs" in exported
    assert exported.count("| evaluation_small |") == 3
    assert exported.endswith("\n")


def test_metric_visualization_series_preserves_report_order(tmp_path: Path) -> None:
    report = BenchmarkReportBuilder().build(
        _run(tmp_path), framework_version="0.14.0-test"
    )
    series = metric_series(report, "workflow_duration_ms")

    assert series.metric == "workflow_duration_ms"
    assert tuple(point.iteration for point in series.points) == (1, 2)
    assert tuple(point.value for point in series.points) == tuple(
        result.workflow_duration_ms for result in report.results
    )
