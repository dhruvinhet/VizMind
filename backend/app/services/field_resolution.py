"""Deterministic reconciliation of semantic fields with dataset columns."""

from collections.abc import Iterable, Mapping
from types import MappingProxyType

from app.models.intent import IntentTensor

_AGGREGATION_PREFIXES: Mapping[str, tuple[str, ...]] = MappingProxyType(
    {
        "sum": ("sum of ", "total "),
        "average": ("average of ", "average ", "mean of ", "mean "),
        "count": ("count of ", "number of "),
        "minimum": ("minimum of ", "minimum ", "min of ", "min "),
        "maximum": ("maximum of ", "maximum ", "max of ", "max "),
        "median": ("median of ", "median "),
        "distinct_count": ("distinct count of ", "unique count of "),
    }
)


def resolve_intent_fields(
    intent: IntentTensor,
    columns: Iterable[str],
) -> IntentTensor:
    """Resolve provider field spelling against canonical dataset columns.

    Exact column names always win. Aggregation language is removed only when the
    provider declared the matching aggregation and the remainder exactly matches
    a real column, case-insensitively.
    """
    canonical = {column.casefold(): column for column in columns}
    aggregation_fields: dict[str, str] = {}
    aggregations = []
    for aggregation in intent.aggregations:
        resolved = _resolve_aggregation_field(
            aggregation.measure,
            aggregation.function,
            canonical,
        )
        aggregation_fields[aggregation.measure] = resolved
        aggregations.append(aggregation.model_copy(update={"measure": resolved}))

    def resolve(field: str) -> str:
        return aggregation_fields.get(field, canonical.get(field.casefold(), field))

    return intent.model_copy(
        update={
            "measures": [resolve(field) for field in intent.measures],
            "dimensions": [resolve(field) for field in intent.dimensions],
            "filters": [
                item.model_copy(update={"field": resolve(item.field)})
                for item in intent.filters
            ],
            "aggregations": aggregations,
            "sorting": [
                item.model_copy(update={"field": resolve(item.field)})
                for item in intent.sorting
            ],
        }
    )


def _resolve_aggregation_field(
    field: str,
    function: str,
    canonical: Mapping[str, str],
) -> str:
    exact = canonical.get(field.casefold())
    if exact is not None:
        return exact
    folded = field.casefold()
    for prefix in _AGGREGATION_PREFIXES.get(function, ()):
        if folded.startswith(prefix):
            candidate = field[len(prefix) :].strip()
            resolved = canonical.get(candidate.casefold())
            if resolved is not None:
                return resolved
    return field
