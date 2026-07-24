"""Dataset-aware semantic role correction tests."""

from pathlib import Path

from app.data.analyzer import DatasetAnalyzer
from app.data.dataset import Dataset
from app.models.intent import AggregationIntent, IntentTensor
from app.services.intent_grounding import ground_intent_roles


def _dataset(tmp_path: Path) -> Dataset:
    source = tmp_path / "farms.csv"
    source.write_text(
        "farm_id,region,crop_type,yield\n"
        "F1,North,Wheat,12\n"
        "F2,North,Rice,10\n"
        "F3,South,Wheat,14\n",
        encoding="utf-8",
    )
    return DatasetAnalyzer().analyze(source)


def test_categorical_measure_becomes_counted_grouping_dimension(tmp_path: Path) -> None:
    intent = IntentTensor(
        original_query="In which region is each crop type more common?",
        task="comparison",
        dimensions=["region"],
        measures=["crop_type"],
        chart_preferences=["bar"],
    )

    grounded = ground_intent_roles(intent, _dataset(tmp_path))

    assert grounded.measures == ["crop_type"]
    assert grounded.dimensions == ["region", "crop_type"]
    assert grounded.aggregations == [
        AggregationIntent(measure="crop_type", function="count")
    ]
    assert grounded.metadata["schema_role_corrections"]


def test_categorical_field_groups_an_existing_numeric_measure(tmp_path: Path) -> None:
    intent = IntentTensor(
        original_query="Compare yield by crop type.",
        task="comparison",
        dimensions=["region"],
        measures=["yield", "crop_type"],
    )

    grounded = ground_intent_roles(intent, _dataset(tmp_path))

    assert grounded.measures == ["yield"]
    assert grounded.dimensions == ["region", "crop_type"]


def test_explicit_invalid_numeric_aggregation_is_not_silently_changed(
    tmp_path: Path,
) -> None:
    aggregation = AggregationIntent(measure="crop_type", function="sum")
    intent = IntentTensor(
        original_query="Sum crop type.",
        task="summary",
        measures=["crop_type"],
        aggregations=[aggregation],
    )

    grounded = ground_intent_roles(intent, _dataset(tmp_path))

    assert grounded.measures == ["crop_type"]
    assert grounded.aggregations == [aggregation]


def test_numeric_correlation_dimension_becomes_measure(tmp_path: Path) -> None:
    intent = IntentTensor(
        original_query="Show the relationship between yield and rainfall.",
        task="correlation",
        measures=["yield"],
        dimensions=["rainfall"],
        chart_preferences=["scatter"],
    )
    source = tmp_path / "weather.csv"
    source.write_text("yield,rainfall\n12,90\n14,110\n", encoding="utf-8")
    dataset = DatasetAnalyzer().analyze(source)

    grounded = ground_intent_roles(intent, dataset)

    assert grounded.measures == ["yield", "rainfall"]
    assert grounded.dimensions == []
