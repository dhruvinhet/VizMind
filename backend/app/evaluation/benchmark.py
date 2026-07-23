"""External timing, CPU, and Python memory measurement helpers."""

import tracemalloc
from collections.abc import Callable
from dataclasses import dataclass
from time import perf_counter, process_time


@dataclass(frozen=True, slots=True)
class Measurement[ValueT]:
    value: ValueT
    duration_ms: float
    cpu_time_ms: float
    peak_memory_mb: float


def measure[ValueT](operation: Callable[[], ValueT]) -> Measurement[ValueT]:
    """Measure one public API call without modifying or wrapping its internals."""
    tracing_before = tracemalloc.is_tracing()
    if not tracing_before:
        tracemalloc.start()
    tracemalloc.reset_peak()
    started = perf_counter()
    cpu_started = process_time()
    try:
        value = operation()
    finally:
        duration_ms = round(max(0.0, (perf_counter() - started) * 1000), 6)
        cpu_time_ms = round(max(0.0, (process_time() - cpu_started) * 1000), 6)
        _, peak = tracemalloc.get_traced_memory()
        peak_memory_mb = round(peak / (1024 * 1024), 6)
        if not tracing_before:
            tracemalloc.stop()
    return Measurement(
        value=value,
        duration_ms=duration_ms,
        cpu_time_ms=cpu_time_ms,
        peak_memory_mb=peak_memory_mb,
    )
