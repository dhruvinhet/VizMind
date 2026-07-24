"""Deterministic reconciliation of semantic fields with dataset columns."""

import re
import unicodedata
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


class FieldResolutionError(ValueError):
    """Raised when semantic fields cannot be bound to one real column."""

    def __init__(self, message: str, *, fields: tuple[str, ...]) -> None:
        self.fields = fields
        super().__init__(message)


def resolve_intent_fields(
    intent: IntentTensor,
    columns: Iterable[str],
) -> IntentTensor:
    """Resolve provider field spelling against canonical dataset columns.

    Exact column names always win. Aggregation language is removed only when the
    provider declared the matching aggregation and the remainder exactly matches
    a real column, case-insensitively.
    """
    canonical = _canonical_columns(columns)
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
        resolved = aggregation_fields.get(field)
        if resolved is not None:
            return resolved
        return _resolve(field, canonical)

    try:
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
    except FieldResolutionError:
        raise


def _resolve_aggregation_field(
    field: str,
    function: str,
    canonical: Mapping[str, str],
) -> str:
    try:
        return _resolve(field, canonical)
    except FieldResolutionError:
        pass
    folded = _normalized_field(field)
    for prefix in _AGGREGATION_PREFIXES.get(function, ()):
        normalized_prefix = _normalized_field(prefix)
        if folded.startswith(f"{normalized_prefix} "):
            candidate = folded[len(normalized_prefix) :].strip()
            resolved = canonical.get(candidate)
            if resolved is not None:
                return resolved
    raise FieldResolutionError(
        f"Field '{field}' does not exist in the dataset schema",
        fields=(field,),
    )


def _canonical_columns(columns: Iterable[str]) -> dict[str, str]:
    canonical: dict[str, str] = {}
    collisions: dict[str, list[str]] = {}
    for column in columns:
        normalized = _normalized_field(column)
        existing = canonical.get(normalized)
        if existing is not None and existing != column:
            collisions.setdefault(normalized, [existing]).append(column)
        else:
            canonical[normalized] = column
    if collisions:
        ambiguous = tuple(
            sorted({item for values in collisions.values() for item in values})
        )
        raise FieldResolutionError(
            "Dataset columns are ambiguous after Unicode and case normalization",
            fields=ambiguous,
        )
    return canonical


def _resolve(field: str, canonical: Mapping[str, str]) -> str:
    resolved = canonical.get(_normalized_field(field))
    if resolved is None:
        raise FieldResolutionError(
            f"Field '{field}' does not exist in the dataset schema",
            fields=(field,),
        )
    return resolved


def _normalized_field(field: str) -> str:
    normalized = unicodedata.normalize("NFKC", field).strip().casefold()
    return re.sub(r"\s+", " ", normalized)
