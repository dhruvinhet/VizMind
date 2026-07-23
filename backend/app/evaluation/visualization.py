"""Renderer-neutral metric series for downstream research visualization."""

from typing import Literal

from app.evaluation.models import BenchmarkReport, MetricPoint, MetricSeries

MetricName = Literal[
    "workflow_duration_ms",
    "dataset_duration_ms",
    "peak_memory_mb",
    "cpu_time_ms",
]


def metric_series(report: BenchmarkReport, metric: MetricName) -> MetricSeries:
    return MetricSeries(
        metric=metric,
        points=tuple(
            MetricPoint(
                scenario=result.scenario,
                iteration=result.iteration,
                value=float(getattr(result, metric)),
            )
            for result in report.results
        ),
    )
