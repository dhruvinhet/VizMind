"""Deterministic correctness, repeatability, and summary metric calculations."""

import math
import statistics
from collections import Counter

from app.evaluation.models import BenchmarkResult, BenchmarkSummary, MetricStatistics
from app.orchestrator.context import WorkflowContext
from app.orchestrator.models import WorkflowStatus


def explanation_completeness(context: WorkflowContext) -> float:
    explanation = context.explanation
    if explanation is None:
        return 0.0
    checks = (
        bool(explanation.summary),
        bool(explanation.decision_steps),
        bool(explanation.selected_chart_reason),
        bool(explanation.heuristic_summary.winning_reason),
        explanation.validation_summary.rules_executed >= 0,
    )
    return round(sum(checks) / len(checks), 6)


def constraint_satisfaction(context: WorkflowContext) -> float:
    report = context.validation_report
    if report is None:
        return 0.0
    executed = report.validation_metadata.rules_executed
    if executed == 0:
        return 1.0 if report.is_valid else 0.0
    return round(report.validation_metadata.rules_passed / executed, 6)


def visualization_is_valid(context: WorkflowContext) -> bool:
    output = context.renderer_output
    report = context.validation_report
    return bool(
        context.status is WorkflowStatus.COMPLETED
        and report is not None
        and report.is_valid
        and output is not None
        and output.renderer
        and output.media_type
        and output.specification
    )


def repeatability_score(fingerprints: tuple[str | None, ...]) -> float:
    comparable = tuple(item for item in fingerprints if item is not None)
    if not comparable:
        return 0.0
    most_common = Counter(comparable).most_common(1)[0][1]
    return round(most_common / len(fingerprints), 6)


def metric_statistics(values: tuple[float, ...]) -> MetricStatistics:
    if not values:
        return MetricStatistics(
            count=0, minimum=0.0, maximum=0.0, mean=0.0, median=0.0, p95=0.0
        )
    ordered = tuple(sorted(values))
    rank = max(0, math.ceil(0.95 * len(ordered)) - 1)
    return MetricStatistics(
        count=len(ordered),
        minimum=round(ordered[0], 6),
        maximum=round(ordered[-1], 6),
        mean=round(statistics.fmean(ordered), 6),
        median=round(statistics.median(ordered), 6),
        p95=round(ordered[rank], 6),
    )


def benchmark_summary(results: tuple[BenchmarkResult, ...]) -> BenchmarkSummary:
    total = len(results)
    successful = sum(result.success for result in results)
    divisor = total or 1
    return BenchmarkSummary(
        total_runs=total,
        successful_runs=successful,
        workflow_success_rate=round(
            sum(result.workflow_success for result in results) / divisor, 6
        ),
        visualization_validity_rate=round(
            sum(result.visualization_validity for result in results) / divisor, 6
        ),
        average_explanation_completeness=round(
            sum(result.explanation_completeness for result in results) / divisor, 6
        ),
        average_constraint_satisfaction=round(
            sum(result.constraint_satisfaction for result in results) / divisor, 6
        ),
        average_repeatability_score=round(
            sum(result.repeatability_score for result in results) / divisor, 6
        ),
        workflow_duration_ms=metric_statistics(
            tuple(result.workflow_duration_ms for result in results)
        ),
        dataset_duration_ms=metric_statistics(
            tuple(result.dataset_duration_ms for result in results)
        ),
        peak_memory_mb=metric_statistics(
            tuple(result.peak_memory_mb for result in results)
        ),
        cpu_time_ms=metric_statistics(tuple(result.cpu_time_ms for result in results)),
    )
