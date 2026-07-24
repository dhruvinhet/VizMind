# VizMind Performance and Scalability Audit

## Executive finding

VizMind has no viable large-data execution path. It repeatedly materializes and scans the complete dataset, returns it through JSON, then materializes it again in the browser. Performance scales with source rows/cells even when a chart needs only a tiny aggregate.

## Memory-copy path

For a file upload, the following can coexist:

1. Starlette multipart buffers and `await file.read()` bytes.
2. Bytes passed to `TemporaryUploadStore` and written to disk.
3. `DatasetLoader.read_bytes()` checksum copy.
4. CSV/Excel/JSON parser source structures.
5. Nested normalized row tuples.
6. Pydantic model structures plus inferred/profile frequency structures.
7. Serialized workflow JSON containing every row.
8. ASGI/HTTP response buffers.
9. Axios parsed object graph.
10. `rowsAsRecords()` objects and Vega dataflow structures.

Peak resident memory can be many times the file size. Two Uvicorn workers do not share state and double baseline resources while making correctness worse.

## Backend hot spots

| Area | Complexity / behavior | Impact |
|---|---|---|
| Upload | one complete read | unbounded memory before validation |
| Checksum | complete `read_bytes`, then parse again | duplicate I/O and memory |
| CSV/Excel | tuple of every source row, then normalized tuple | multiple full datasets |
| Column access | scans every row for each column | O(rows × columns), repeated across stages |
| Missing profile | extracts each column twice | avoidable 2× scan |
| Duplicate rows | full `set(rows)` | O(rows) extra memory |
| Numeric statistics | sort every numeric column | O(columns × rows log rows) |
| Categorical stats | retain full frequency list | O(distinct values) memory and response |
| Relationships | unique/nonunique column pairs with repeated sets | potentially O(columns² × rows) |
| Serialization | complete workflow/raw table/trace | large CPU, memory, latency |
| DB connectors | `fetchall()` | unbounded client memory |
| REST/Parquet | full response/read + list conversion | no streaming/pushdown |
| LLM providers | new HTTP client per call | lost connection pooling |

The reported `profile.memory_usage_bytes` is just compact JSON byte length, not resident/peak memory, and should not be used for capacity planning.

## Frontend hot spots

- `structuredClone()` duplicates the renderer spec.
- `rowsAsRecords()` maps every cell into new record objects even though the preview shows eight rows.
- Vega-Lite parses and transforms the entire raw dataset on the main thread.
- SVG is forced for every chart; thousands of marks create large DOM/SVG trees.
- `DataTable` renders every column for its eight rows; 500 columns still create thousands of cells.
- JSON spec/previews are not virtualized.
- Notifications and workflow history are capped only for history (20), not notices.
- Vega runtime chunks are large (production build: runtime about 521 kB uncompressed; main and Vega-Lite chunks about 291/279 kB), acceptable when lazy-loaded but material on slow clients.

## Concurrency and throughput

- Workflow endpoints are synchronous `def` handlers running in FastAPI's thread pool. Dataset CPU and blocking orchestration consume worker threads.
- Semantic parsing creates an event loop with `asyncio.run()` in a thread and creates a fresh HTTP client. There is no request concurrency semaphore.
- No job queue, backpressure, per-tenant concurrency, queue timeout, or admission control exists.
- Two process-local workers cannot share an upload, so adding workers decreases correctness rather than simply increasing throughput.
- CPU-heavy Python loops and Pydantic validation are GIL-bound; more threads will not scale profiling effectively.

## Benchmark-framework limitations

- `BenchmarkRunner` loads the dataset through the connector, then `WorkflowEngine` loads it again from the scenario path. Timings do not represent an integrated connector workflow and duplicate work.
- Stage timing fields for planning, validation, and rendering are always `None`.
- `tracemalloc` reports Python allocations only, missing PyArrow/native/OpenPyXL/process RSS.
- Default “large” scenario is 10,000 rows, far below the requested millions-row production case.
- Scenarios use clean synthetic CSV and an external semantic provider, so results mix provider latency with pipeline performance and do not isolate regressions.
- CI runs only the smoke configuration and has no performance threshold/regression comparison.

## Scalability targets and required changes

1. Define hard SLO/budgets: maximum compressed/decompressed bytes, rows, columns, cells, string length, categories, workflow duration, response bytes, and concurrent jobs.
2. Stream upload to shared storage while hashing; validate archive expansion ratio and content.
3. Use columnar batches and projections. Compute approximate/incremental profiles and top-K/cardinality sketches.
4. Generate a bounded transformation/aggregate server-side; send only chart-ready rows (for example ≤10,000 marks) and a paginated preview.
5. Use background workers with cancellation/deadlines, shared state, admission control, retries only for safe provider failures, and idempotency.
6. Pool HTTP/database connections and use server-side cursors, page/row limits, and Parquet predicate/column pushdown.
7. Cache analysis by content checksum + sheet + normalization version, while preserving tenant isolation and invalidation.
8. Measure wall time, CPU, RSS/native memory, bytes read/written, response size, marks, and per-stage duration.
9. Add stress gates for 100/500 columns, 1M+ rows, high cardinality, large XLSX archives, and concurrent users.

## Performance score

**24/100.** Small-fixture determinism is good; production scale, bounded resource use, and concurrency design are absent.
