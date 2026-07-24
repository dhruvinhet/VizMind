"""Dataset-aware semantic field reconciliation tests."""

import pytest

from app.models.intent import AggregationIntent, IntentTensor, SortIntent
from app.services.field_resolution import FieldResolutionError, resolve_intent_fields


def test_aggregation_language_resolves_to_existing_dataset_column() -> None:
    intent = IntentTensor(
        original_query="Compare total Revenue by Region.",
        task="comparison",
        measures=["total Revenue"],
        dimensions=["region"],
        aggregations=[AggregationIntent(measure="total Revenue", function="sum")],
        sorting=[SortIntent(field="total Revenue", direction="descending")],
    )

    resolved = resolve_intent_fields(intent, ("Date", "Region", "Revenue"))

    assert resolved.measures == ["Revenue"]
    assert resolved.dimensions == ["Region"]
    assert resolved.aggregations[0].measure == "Revenue"
    assert resolved.sorting[0].field == "Revenue"


def test_exact_column_name_wins_over_aggregation_word_normalization() -> None:
    intent = IntentTensor(
        original_query="Show total revenue.",
        task="summary",
        measures=["Total Revenue"],
        aggregations=[AggregationIntent(measure="Total Revenue", function="sum")],
    )

    resolved = resolve_intent_fields(intent, ("Total Revenue", "Revenue"))

    assert resolved.measures == ["Total Revenue"]
    assert resolved.aggregations[0].measure == "Total Revenue"


def test_unknown_semantic_field_is_rejected_before_planning() -> None:
    intent = IntentTensor(
        original_query="Show total Profit.",
        task="summary",
        measures=["total Profit"],
        aggregations=[AggregationIntent(measure="total Profit", function="sum")],
    )

    with pytest.raises(FieldResolutionError, match="does not exist") as error:
        resolve_intent_fields(intent, ("Revenue",))

    assert error.value.fields == ("total Profit",)


def test_unicode_casefold_column_collision_is_rejected() -> None:
    intent = IntentTensor(
        original_query="Show revenue.",
        task="summary",
        measures=["Revenue"],
    )

    with pytest.raises(FieldResolutionError, match="ambiguous") as error:
        resolve_intent_fields(intent, ("Revenue", " revenue "))

    assert error.value.fields == (" revenue ", "Revenue")
