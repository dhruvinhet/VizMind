"""Deterministic synthetic dataset materialization for benchmark scenarios."""

import csv
import hashlib
from datetime import date, timedelta
from pathlib import Path

from app.evaluation.models import BenchmarkScenario, DatasetDescriptor
from app.evaluation.scenarios import DatasetProfile, ScenarioDefinition


class ScenarioDatasetFactory:
    """Create reproducible CSV fixtures without random number generation."""

    def materialize(
        self, definition: ScenarioDefinition, directory: str | Path
    ) -> BenchmarkScenario:
        target_directory = Path(directory)
        target_directory.mkdir(parents=True, exist_ok=True)
        path = target_directory / f"{definition.name}.csv"
        columns = _columns(definition)
        with path.open("w", encoding="utf-8", newline="") as output:
            writer = csv.writer(output, lineterminator="\n")
            writer.writerow(columns)
            for row_index in range(definition.rows):
                writer.writerow(_row(definition, row_index, columns))
        checksum = hashlib.sha256(path.read_bytes()).hexdigest()
        descriptor = DatasetDescriptor(
            name=definition.name,
            path=path,
            row_count=definition.rows,
            column_count=len(columns),
            checksum=checksum,
            profile=definition.profile.value,
        )
        return BenchmarkScenario(
            name=definition.name,
            description=definition.description,
            dataset=descriptor,
            query=definition.query,
            iterations=definition.iterations,
        )


def _columns(definition: ScenarioDefinition) -> tuple[str, ...]:
    if definition.profile is DatasetProfile.TIME_SERIES:
        return ("date", "category", "value", "volume")
    if definition.profile is DatasetProfile.MIXED_TYPES:
        return ("id", "category", "value", "active", "date", "note")
    if definition.profile is DatasetProfile.WIDE:
        return ("category",) + tuple(
            f"metric_{index}" for index in range(1, definition.columns)
        )
    base = ("id", "category", "value", "group")
    extras = tuple(f"metric_{index}" for index in range(1, definition.columns - 3))
    return base + extras


def _row(
    definition: ScenarioDefinition,
    index: int,
    columns: tuple[str, ...],
) -> tuple[object, ...]:
    profile = definition.profile
    if profile is DatasetProfile.TIME_SERIES:
        return (
            (date(2020, 1, 1) + timedelta(days=index)).isoformat(),
            f"category_{index % 12}",
            (index * 17) % 1000,
            (index * 7) % 200,
        )
    if profile is DatasetProfile.MIXED_TYPES:
        return (
            index,
            f"category_{index % 10}",
            round((index * 1.25) % 500, 2),
            index % 2 == 0,
            (date(2022, 1, 1) + timedelta(days=index)).isoformat(),
            f"record_{index}",
        )
    category = (
        f"category_{index}"
        if profile is DatasetProfile.HIGH_CARDINALITY
        else f"category_{index % 20}"
    )
    values: list[object] = [index, category, (index * 13) % 1000, f"group_{index % 5}"]
    values.extend(
        (index * (column_index + 3)) % 997 for column_index in range(4, len(columns))
    )
    if profile is DatasetProfile.WIDE:
        values = [category]
        values.extend(
            (index * (column_index + 3)) % 997
            for column_index in range(1, len(columns))
        )
    if profile is DatasetProfile.MISSING_HEAVY:
        values = [
            "" if (index + offset) % 3 else value for offset, value in enumerate(values)
        ]
    return tuple(values)
