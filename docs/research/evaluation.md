# Evaluation framework

The evaluation package measures public connector and `WorkflowEngine` calls without
instrumenting framework internals.

## Dimensions

- Workflow and dataset latency
- Process CPU time
- Peak Python allocation memory
- Workflow and connector success
- Visualization validity
- Explanation completeness
- Constraint satisfaction
- Deterministic output repeatability

Eight deterministic scenario profiles cover scale, width, cardinality, temporal
data, mixed types, and missing values. Results are immutable and aggregate into
minimum, maximum, mean, median, and p95 statistics.

JSON, CSV, and Markdown exporters contain overall summaries, per-scenario summaries,
and per-run details. Total workflow timing is public; unavailable per-stage timings
remain null rather than relying on internal events.

See the [reproducibility guide](reproducibility.md) to run packaged experiments.
