"""Deterministic JSON, CSV, and Markdown benchmark exporters."""

import csv
import io
import json
from abc import ABC, abstractmethod

from app.evaluation.models import BenchmarkReport, BenchmarkResult, BenchmarkSummary


class BenchmarkExporter(ABC):
    @abstractmethod
    def export(self, report: BenchmarkReport) -> str:
        """Return one deterministic textual report."""


class JSONExporter(BenchmarkExporter):
    def export(self, report: BenchmarkReport) -> str:
        return (
            json.dumps(
                report.model_dump(mode="json"),
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
            + "\n"
        )


_CSV_COLUMNS = (
    "record_type",
    "scenario",
    "iteration",
    "benchmark_id",
    "dataset",
    "dataset_rows",
    "dataset_columns",
    "dataset_checksum",
    "connector",
    "workflow_duration_ms",
    "dataset_duration_ms",
    "planning_duration_ms",
    "validation_duration_ms",
    "render_duration_ms",
    "peak_memory_mb",
    "cpu_time_ms",
    "workflow_success_rate",
    "visualization_validity_rate",
    "workflow_success",
    "dataset_loading_success",
    "connector_success",
    "visualization_validity",
    "explanation_completeness",
    "constraint_satisfaction",
    "repeatability_score",
    "success",
    "errors",
    "output_fingerprint",
)


class CSVExporter(BenchmarkExporter):
    def export(self, report: BenchmarkReport) -> str:
        output = io.StringIO(newline="")
        writer = csv.DictWriter(output, fieldnames=_CSV_COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerow(_summary_row("overall_summary", "__overall__", report.summary))
        for scenario in sorted(report.scenario_summaries):
            writer.writerow(
                _summary_row(
                    "scenario_summary",
                    scenario,
                    report.scenario_summaries[scenario],
                )
            )
        for result in report.results:
            writer.writerow(_result_row(result))
        return output.getvalue()


class MarkdownExporter(BenchmarkExporter):
    def export(self, report: BenchmarkReport) -> str:
        summary = report.summary
        lines = [
            f"# VizMind Benchmark Report `{report.report_id}`",
            "",
            f"Framework version: `{report.framework_version}`",
            "",
            "## Summary",
            "",
            "| Runs | Success rate | Valid visuals | Mean workflow ms | "
            "Mean dataset ms | Repeatability |",
            "|---:|---:|---:|---:|---:|---:|",
            (
                f"| {summary.total_runs} | {summary.workflow_success_rate:.6f} | "
                f"{summary.visualization_validity_rate:.6f} | "
                f"{summary.workflow_duration_ms.mean:.6f} | "
                f"{summary.dataset_duration_ms.mean:.6f} | "
                f"{summary.average_repeatability_score:.6f} |"
            ),
            "",
            "## Scenario summaries",
            "",
            "| Scenario | Runs | Success rate | Mean workflow ms | Repeatability |",
            "|---|---:|---:|---:|---:|",
        ]
        lines.extend(
            (
                f"| {scenario} | {item.total_runs} | "
                f"{item.workflow_success_rate:.6f} | "
                f"{item.workflow_duration_ms.mean:.6f} | "
                f"{item.average_repeatability_score:.6f} |"
            )
            for scenario, item in sorted(report.scenario_summaries.items())
        )
        lines.extend(
            [
                "",
                "## Runs",
                "",
                "| Scenario | Iteration | Workflow ms | Dataset ms | Valid | "
                "Explanation | Constraints | Repeatability | Success | Errors |",
                "|---|---:|---:|---:|:---:|---:|---:|---:|:---:|---|",
            ]
        )
        lines.extend(
            (
                f"| {result.scenario} | {result.iteration} | "
                f"{result.workflow_duration_ms:.6f} | "
                f"{result.dataset_duration_ms:.6f} | "
                f"{'yes' if result.visualization_validity else 'no'} | "
                f"{result.explanation_completeness:.6f} | "
                f"{result.constraint_satisfaction:.6f} | "
                f"{result.repeatability_score:.6f} | "
                f"{'yes' if result.success else 'no'} | "
                f"{'; '.join(result.errors) or '—'} |"
            )
            for result in report.results
        )
        return "\n".join(lines) + "\n"


def _summary_row(
    record_type: str, scenario: str, summary: BenchmarkSummary
) -> dict[str, object]:
    return {
        "record_type": record_type,
        "scenario": scenario,
        "workflow_duration_ms": summary.workflow_duration_ms.mean,
        "dataset_duration_ms": summary.dataset_duration_ms.mean,
        "peak_memory_mb": summary.peak_memory_mb.mean,
        "cpu_time_ms": summary.cpu_time_ms.mean,
        "workflow_success_rate": summary.workflow_success_rate,
        "visualization_validity_rate": summary.visualization_validity_rate,
        "explanation_completeness": summary.average_explanation_completeness,
        "constraint_satisfaction": summary.average_constraint_satisfaction,
        "repeatability_score": summary.average_repeatability_score,
        "success": summary.successful_runs,
    }


def _result_row(result: BenchmarkResult) -> dict[str, object]:
    return {
        "record_type": "run",
        "scenario": result.scenario,
        "iteration": result.iteration,
        "benchmark_id": result.benchmark_id,
        "dataset": result.dataset.name,
        "dataset_rows": result.dataset.row_count,
        "dataset_columns": result.dataset.column_count,
        "dataset_checksum": result.dataset.checksum,
        "connector": result.connector,
        "workflow_duration_ms": result.workflow_duration_ms,
        "dataset_duration_ms": result.dataset_duration_ms,
        "planning_duration_ms": result.planning_duration_ms,
        "validation_duration_ms": result.validation_duration_ms,
        "render_duration_ms": result.render_duration_ms,
        "peak_memory_mb": result.peak_memory_mb,
        "cpu_time_ms": result.cpu_time_ms,
        "workflow_success_rate": int(result.workflow_success),
        "visualization_validity_rate": int(result.visualization_validity),
        "workflow_success": result.workflow_success,
        "dataset_loading_success": result.dataset_loading_success,
        "connector_success": result.connector_success,
        "visualization_validity": result.visualization_validity,
        "explanation_completeness": result.explanation_completeness,
        "constraint_satisfaction": result.constraint_satisfaction,
        "repeatability_score": result.repeatability_score,
        "success": result.success,
        "errors": ";".join(result.errors),
        "output_fingerprint": result.output_fingerprint,
    }
