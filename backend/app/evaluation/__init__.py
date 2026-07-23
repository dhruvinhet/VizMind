"""Deterministic benchmarking and research evaluation framework."""

from app.evaluation.datasets import ScenarioDatasetFactory
from app.evaluation.exporters import CSVExporter, JSONExporter, MarkdownExporter
from app.evaluation.metrics import (
    benchmark_summary,
    constraint_satisfaction,
    explanation_completeness,
    metric_statistics,
    repeatability_score,
    visualization_is_valid,
)
from app.evaluation.models import (
    BenchmarkReport,
    BenchmarkResult,
    BenchmarkScenario,
    BenchmarkSummary,
    DatasetDescriptor,
    MetricSeries,
    MetricStatistics,
)
from app.evaluation.reports import BenchmarkReportBuilder
from app.evaluation.runner import BenchmarkRunner
from app.evaluation.scenarios import (
    DatasetProfile,
    ScenarioDefinition,
    benchmark_scenario_library,
)
from app.evaluation.visualization import metric_series

__all__ = [
    "BenchmarkReport",
    "BenchmarkReportBuilder",
    "BenchmarkResult",
    "BenchmarkRunner",
    "BenchmarkScenario",
    "BenchmarkSummary",
    "CSVExporter",
    "DatasetDescriptor",
    "DatasetProfile",
    "JSONExporter",
    "MarkdownExporter",
    "MetricSeries",
    "MetricStatistics",
    "ScenarioDatasetFactory",
    "ScenarioDefinition",
    "benchmark_scenario_library",
    "benchmark_summary",
    "constraint_satisfaction",
    "explanation_completeness",
    "metric_statistics",
    "metric_series",
    "repeatability_score",
    "visualization_is_valid",
]
