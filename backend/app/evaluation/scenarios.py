"""Deterministic research scenario definitions."""

from dataclasses import dataclass
from enum import StrEnum


class DatasetProfile(StrEnum):
    SMALL = "small"
    MEDIUM = "medium"
    LARGE = "large"
    WIDE = "wide"
    HIGH_CARDINALITY = "high_cardinality"
    TIME_SERIES = "time_series"
    MIXED_TYPES = "mixed_types"
    MISSING_HEAVY = "missing_heavy"


@dataclass(frozen=True, slots=True)
class ScenarioDefinition:
    name: str
    description: str
    profile: DatasetProfile
    rows: int
    columns: int
    query: str
    iterations: int = 3


def benchmark_scenario_library() -> tuple[ScenarioDefinition, ...]:
    """Return all required scenarios in stable evaluation order."""
    return (
        ScenarioDefinition(
            "small_dataset",
            "Small balanced categorical and numeric dataset.",
            DatasetProfile.SMALL,
            100,
            4,
            "Compare total value by category.",
        ),
        ScenarioDefinition(
            "medium_dataset",
            "Medium balanced categorical and numeric dataset.",
            DatasetProfile.MEDIUM,
            1_000,
            6,
            "Compare total value by category.",
        ),
        ScenarioDefinition(
            "large_dataset",
            "Large balanced categorical and numeric dataset.",
            DatasetProfile.LARGE,
            10_000,
            8,
            "Compare total value by category.",
        ),
        ScenarioDefinition(
            "wide_dataset",
            "Dataset with many numeric columns.",
            DatasetProfile.WIDE,
            250,
            100,
            "Compare metric_1 by category.",
        ),
        ScenarioDefinition(
            "high_cardinality",
            "Categorical data with nearly unique values.",
            DatasetProfile.HIGH_CARDINALITY,
            1_000,
            4,
            "Compare value by category.",
        ),
        ScenarioDefinition(
            "time_series",
            "Chronological observations with numeric measures.",
            DatasetProfile.TIME_SERIES,
            1_000,
            4,
            "Show the value trend over date.",
        ),
        ScenarioDefinition(
            "mixed_types",
            "Mixed numeric, categorical, boolean, and temporal values.",
            DatasetProfile.MIXED_TYPES,
            500,
            6,
            "Compare value by category.",
        ),
        ScenarioDefinition(
            "missing_value_heavy",
            "Dataset containing a high proportion of missing cells.",
            DatasetProfile.MISSING_HEAVY,
            500,
            6,
            "Compare available value by category.",
        ),
    )
