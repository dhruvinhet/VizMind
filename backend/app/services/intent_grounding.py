"""Deterministic reconciliation of semantic roles with a canonical dataset."""

import re

from pydantic import JsonValue

from app.data.dataset import Dataset
from app.data.schema import SemanticType
from app.models.intent import AggregationIntent, IntentTensor

COUNT_AGGREGATIONS = {"count", "distinct_count"}
FREQUENCY_LANGUAGE = re.compile(
    r"\b(count|frequency|frequent|common|more|most|fewer|fewest|least|"
    r"how many|number of)\b",
    re.IGNORECASE,
)


def ground_intent_roles(intent: IntentTensor, dataset: Dataset) -> IntentTensor:
    """Correct provider role mistakes using authoritative schema types.

    Numeric measures are preserved. A non-numeric field mislabeled as a measure
    is treated as a grouping dimension. When it is the only requested measure,
    a deterministic count supplies the quantitative value needed by charts.
    Explicit invalid numeric aggregations are preserved for validation rather
    than silently changing the user's requested calculation.
    """
    semantic_types = {
        column.name: column.semantic_type for column in dataset.schema.columns
    }
    aggregations = {item.measure: item for item in intent.aggregations}
    corrections: list[JsonValue] = []
    measures_to_ground = list(intent.measures)
    dimensions: list[str] = []
    correlation_task = intent.task.strip().casefold() in {
        "correlation",
        "relationship",
    }
    for field in intent.dimensions:
        if correlation_task and semantic_types.get(field) is SemanticType.NUMERIC:
            measures_to_ground.append(field)
            corrections.append(
                f"Reclassified numeric correlation field '{field}' as a measure"
            )
        else:
            dimensions.append(field)
    numeric_measures = [
        field
        for field in measures_to_ground
        if semantic_types.get(field) is SemanticType.NUMERIC
    ]
    measures: list[str] = []
    updated_aggregations = list(intent.aggregations)
    frequency_requested = bool(FREQUENCY_LANGUAGE.search(intent.original_query))

    for field in measures_to_ground:
        if semantic_types.get(field) is SemanticType.NUMERIC:
            measures.append(field)
            continue

        aggregation = aggregations.get(field)
        if aggregation is not None and aggregation.function not in COUNT_AGGREGATIONS:
            measures.append(field)
            continue

        if aggregation is None and not numeric_measures and not frequency_requested:
            measures.append(field)
            continue

        if field not in dimensions:
            dimensions.append(field)

        if numeric_measures:
            corrections.append(
                f"Reclassified non-numeric measure '{field}' as a dimension"
            )
            continue

        measures.append(field)
        if aggregation is None:
            updated_aggregations.append(
                AggregationIntent(measure=field, function="count")
            )
        corrections.append(
            f"Interpreted non-numeric measure '{field}' as a frequency count"
        )

    chart_preferences = list(intent.chart_preferences)
    if corrections and not numeric_measures:
        chart_preferences = [
            preference
            for preference in chart_preferences
            if preference not in {"histogram", "line", "scatter"}
        ]
        if "bar" not in chart_preferences:
            chart_preferences.insert(0, "bar")

    metadata = dict(intent.metadata)
    if corrections:
        metadata["schema_role_corrections"] = corrections

    return intent.model_copy(
        update={
            "measures": list(dict.fromkeys(measures)),
            "dimensions": list(dict.fromkeys(dimensions)),
            "aggregations": updated_aggregations,
            "chart_preferences": chart_preferences,
            "metadata": metadata,
        }
    )
