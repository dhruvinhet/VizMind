"""Shared scalar types and deterministic value normalization helpers."""

from datetime import date, datetime, time
from math import isfinite

from pydantic import JsonValue

type ScalarValue = str | int | float | bool | datetime | date | time | None


def normalize_scalar(value: object) -> ScalarValue:
    """Normalize supported loader scalars without cleaning their content."""
    if value is None or isinstance(value, (str, bool, int, date, datetime, time)):
        return value
    if isinstance(value, float):
        return value if isfinite(value) else str(value)
    return str(value)


def json_scalar(value: ScalarValue) -> JsonValue:
    """Convert a scalar to a stable JSON-compatible representation."""
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    return value


def scalar_key(value: ScalarValue) -> tuple[str, str]:
    """Return a stable, type-aware key for counting values."""
    normalized = json_scalar(value)
    return type(value).__name__, str(normalized)
