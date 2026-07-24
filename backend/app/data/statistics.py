"""Strongly typed column statistics and deterministic calculations."""

from collections import Counter
from datetime import date, datetime, time
from math import sqrt
from statistics import fmean, median
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, JsonValue, StringConstraints

from app.data.types import ScalarValue, json_scalar, scalar_key

NonEmptyString = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Quartiles(BaseModel):
    """Inclusive numeric quartiles."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    first: float
    second: float
    third: float


class NumericStatistics(BaseModel):
    """Population statistics for non-null numeric values."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    count: int = Field(ge=0)
    mean: float | None
    median: float | None
    minimum: float | None
    maximum: float | None
    standard_deviation: float | None
    variance: float | None
    quartiles: Quartiles | None


class ValueFrequency(BaseModel):
    """One categorical value and its observed frequency."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    value: JsonValue
    count: int = Field(ge=1)


class CategoricalStatistics(BaseModel):
    """Frequency statistics for non-null categorical values."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    unique_count: int = Field(ge=0)
    top_values: tuple[ValueFrequency, ...] = Field(default_factory=tuple)
    frequency: tuple[ValueFrequency, ...] = Field(default_factory=tuple)


class BooleanStatistics(BaseModel):
    """Counts for recognized boolean values."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    true_count: int = Field(ge=0)
    false_count: int = Field(ge=0)


class TemporalStatistics(BaseModel):
    """Range statistics for temporal values."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    minimum: str | None
    maximum: str | None
    span_seconds: float | None = Field(ge=0.0)


class ColumnStatistics(BaseModel):
    """Renderer-independent statistics associated with one column."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    numeric: NumericStatistics | None = None
    categorical: CategoricalStatistics | None = None
    boolean: BooleanStatistics | None = None
    temporal: TemporalStatistics | None = None


def calculate_numeric(values: tuple[float, ...]) -> NumericStatistics:
    """Calculate deterministic population statistics."""
    if not values:
        return NumericStatistics(
            count=0,
            mean=None,
            median=None,
            minimum=None,
            maximum=None,
            standard_deviation=None,
            variance=None,
            quartiles=None,
        )
    ordered = tuple(sorted(values))
    average = fmean(ordered)
    variance = fmean(tuple((value - average) ** 2 for value in ordered))
    return NumericStatistics(
        count=len(ordered),
        mean=average,
        median=float(median(ordered)),
        minimum=ordered[0],
        maximum=ordered[-1],
        standard_deviation=sqrt(variance),
        variance=variance,
        quartiles=Quartiles(
            first=_percentile(ordered, 0.25),
            second=_percentile(ordered, 0.5),
            third=_percentile(ordered, 0.75),
        ),
    )


def calculate_categorical(
    values: tuple[ScalarValue, ...],
    *,
    top_limit: int = 5,
    frequency_limit: int = 100,
) -> CategoricalStatistics:
    """Calculate type-aware categorical frequencies in stable order."""
    representatives: dict[tuple[str, str], ScalarValue] = {}
    counter: Counter[tuple[str, str]] = Counter()
    for value in values:
        key = scalar_key(value)
        representatives.setdefault(key, value)
        counter[key] += 1
    ordered = sorted(counter.items(), key=lambda item: (-item[1], item[0]))
    frequency = tuple(
        ValueFrequency(value=json_scalar(representatives[key]), count=count)
        for key, count in ordered
    )
    return CategoricalStatistics(
        unique_count=len(counter),
        top_values=frequency[:top_limit],
        frequency=frequency[:frequency_limit],
    )


def calculate_temporal(
    values: tuple[date | datetime | time, ...],
) -> TemporalStatistics:
    """Calculate a stable temporal range for like-valued temporal data."""
    if not values:
        return TemporalStatistics(minimum=None, maximum=None, span_seconds=None)
    ordered = tuple(sorted(values, key=lambda value: value.isoformat()))
    first = ordered[0]
    last = ordered[-1]
    span_seconds: float | None = None
    if isinstance(first, datetime) and isinstance(last, datetime):
        try:
            span_seconds = (last - first).total_seconds()
        except TypeError:
            span_seconds = None
    elif (
        isinstance(first, date)
        and not isinstance(first, datetime)
        and isinstance(last, date)
        and not isinstance(last, datetime)
    ):
        span_seconds = float((last - first).days * 86400)
    elif isinstance(first, time) and isinstance(last, time):
        span_seconds = float(_time_seconds(last) - _time_seconds(first))
    return TemporalStatistics(
        minimum=first.isoformat(),
        maximum=last.isoformat(),
        span_seconds=span_seconds,
    )


def _percentile(values: tuple[float, ...], percentile: float) -> float:
    if len(values) == 1:
        return values[0]
    position = (len(values) - 1) * percentile
    lower = int(position)
    upper = min(lower + 1, len(values) - 1)
    fraction = position - lower
    return values[lower] + (values[upper] - values[lower]) * fraction


def _time_seconds(value: time) -> int:
    return value.hour * 3600 + value.minute * 60 + value.second
