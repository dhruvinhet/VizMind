"""Immutable benchmark inputs, results, summaries, and reports."""

from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

NonEmptyString = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class DatasetDescriptor(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: NonEmptyString
    path: Path
    row_count: int = Field(ge=1)
    column_count: int = Field(ge=1)
    checksum: NonEmptyString
    profile: NonEmptyString


class BenchmarkScenario(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: NonEmptyString
    description: NonEmptyString
    dataset: DatasetDescriptor
    query: NonEmptyString
    iterations: int = Field(ge=2)
    connector: NonEmptyString = "csv"


class BenchmarkResult(BaseModel):
    """One immutable externally measured workflow evaluation run."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    benchmark_id: NonEmptyString
    scenario: NonEmptyString
    iteration: int = Field(ge=1)
    dataset: DatasetDescriptor
    connector: NonEmptyString
    workflow_duration_ms: float = Field(ge=0.0)
    dataset_duration_ms: float = Field(ge=0.0)
    planning_duration_ms: float | None = Field(default=None, ge=0.0)
    validation_duration_ms: float | None = Field(default=None, ge=0.0)
    render_duration_ms: float | None = Field(default=None, ge=0.0)
    peak_memory_mb: float = Field(ge=0.0)
    cpu_time_ms: float = Field(ge=0.0)
    workflow_success: bool
    dataset_loading_success: bool
    connector_success: bool
    visualization_validity: bool
    explanation_completeness: float = Field(ge=0.0, le=1.0)
    constraint_satisfaction: float = Field(ge=0.0, le=1.0)
    success: bool
    errors: tuple[str, ...] = Field(default_factory=tuple)
    repeatability_score: float = Field(ge=0.0, le=1.0)
    output_fingerprint: NonEmptyString | None = None


class MetricStatistics(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    count: int = Field(ge=0)
    minimum: float
    maximum: float
    mean: float
    median: float
    p95: float


class BenchmarkSummary(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    total_runs: int = Field(ge=0)
    successful_runs: int = Field(ge=0)
    workflow_success_rate: float = Field(ge=0.0, le=1.0)
    visualization_validity_rate: float = Field(ge=0.0, le=1.0)
    average_explanation_completeness: float = Field(ge=0.0, le=1.0)
    average_constraint_satisfaction: float = Field(ge=0.0, le=1.0)
    average_repeatability_score: float = Field(ge=0.0, le=1.0)
    workflow_duration_ms: MetricStatistics
    dataset_duration_ms: MetricStatistics
    peak_memory_mb: MetricStatistics
    cpu_time_ms: MetricStatistics


class BenchmarkReport(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    report_id: NonEmptyString
    framework_version: NonEmptyString
    summary: BenchmarkSummary
    scenario_summaries: dict[str, BenchmarkSummary]
    results: tuple[BenchmarkResult, ...]


class MetricPoint(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    scenario: NonEmptyString
    iteration: int = Field(ge=1)
    value: float


class MetricSeries(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    metric: Literal[
        "workflow_duration_ms",
        "dataset_duration_ms",
        "peak_memory_mb",
        "cpu_time_ms",
    ]
    points: tuple[MetricPoint, ...]
