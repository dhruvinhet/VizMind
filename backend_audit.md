# VizMind Backend Production-Readiness Audit

Audit date: 2026-07-23  
Scope: `backend/app`, backend configuration, runtime composition, and the executed upload-to-render path. The implementation, not the documentation, is treated as authoritative.

## Executive finding

The backend is cleanly typed and unusually deterministic at the model level, but it is not production-ready. The production command starts two Uvicorn workers while uploads and workflows live only in per-process memory. An upload handled by worker A can therefore be missing when the workflow request reaches worker B; the same applies to result retrieval. The pipeline also gives the planner no dataset schema, so invented fields can pass validation and render successfully. A black-box probe produced a completed workflow, a 100/100 validation score, and a Vega-Lite spec for nonexistent `GhostRegion` and `GhostRevenue` fields.

## Executed path and failure points

| Stage | Actual implementation | Principal failure |
|---|---|---|
| Upload | `api/upload.py` reads the complete `UploadFile`; `TemporaryUploadStore` writes bytes | No size, quota, content-signature, archive, or parse validation; per-worker state |
| Dataset | `DatasetLoader` reads the complete file again and materializes all cells as tuples | Multiple full copies, rigid headers, no sampling/streaming, only CSV/XLSX/JSON |
| Semantic | Provider sees only the user query | No schema grounding; provider may invent or misclassify fields |
| Field resolution | Case-insensitive exact reconciliation | Unknown fields are deliberately retained; case-fold collisions are ambiguous |
| Planning | Beam search consumes `IntentTensor` only | No actual types, cardinalities, null rates, temporal ordering, or data values |
| Validation | Rules consume `VisualizationPlan` only | Cannot detect missing fields or type mismatch; invalid reports do not stop pipeline |
| Explanation | Formats symbolic trace and validation | Can explain a semantically false plan; dataset evidence is absent |
| Rendering | Builds Vega-Lite field references | No data/schema validation; backend output names a data source but carries no data |
| API response | Serializes the complete workflow and raw table | Response grows with the full dataset and duplicates client memory |

## Critical findings

### B-01 — Production multi-worker deployment breaks transient resources

- Affected: `docker/backend.Dockerfile:20`, `backend/app/api/dependencies.py:39-120`.
- Each worker creates its own `TemporaryDirectory`, upload dictionary, and workflow dictionary. Nginx does not provide sticky routing.
- Reproduction: run the declared two-worker command, upload repeatedly, then invoke/retrieve workflows; requests routed to a different worker return `upload_not_found` or `workflow_not_found`.
- Required fix: replace process-local stores with shared durable/object storage and a shared workflow repository, or run one worker only as a temporary mitigation. Add expiry and tenant ownership.

### B-02 — Schema-unaware planning accepts hallucinated fields as valid

- Affected: `orchestrator/stages.py:103-146`, `services/field_resolution.py:21-60`, `planning/planner.py:46-74`, `constraints/validator.py:26-64`.
- The planner and validator never receive `Dataset.schema`. Unknown semantic fields remain unchanged.
- Executed evidence: `GhostRegion` and `GhostRevenue` against a `Region,Revenue` CSV completed; validation returned `is_valid=true`, `overall_score=100`, and the renderer referenced both ghost fields.
- Required fix: introduce dataset-grounded semantic reconciliation and plan validation. Every field, aggregation, filter, sort, channel role, and temporal claim must be checked against the inferred schema before planning and again before rendering.

### B-03 — Whole-dataset materialization makes ordinary requests a memory/CPU denial of service

- Affected: `api/upload.py:43`, `data/loader.py:75-191`, `data/dataset.py`, `data/profile.py:118-173`, `api/serializers.py:58-96`.
- Upload bytes, parsed rows, Pydantic tuples, statistics, serialized JSON, ASGI response bytes, Axios data, and frontend record objects coexist. A million-row workbook can multiply source size several times.
- Required fix: enforce limits first; then stream to storage, sample/profile incrementally, cap returned preview/frequencies/trace, paginate datasets, and execute large analysis in bounded background jobs.

### B-04 — No authentication or ownership boundary exists

- Affected: all `/api/v2` routes and resource stores.
- Anyone who can reach the backend can upload, invoke paid/private LLM infrastructure, and retrieve any known workflow ID. Content-derived upload IDs and deterministic workflow IDs are not authorization.
- Required fix: authenticate, bind every resource to tenant/user/session, authorize every read and action, rate-limit expensive endpoints, and add audit events.

## High-severity findings

1. `ValidationStage` records an invalid report but `ExplanationStage` and `RenderingStage` still run (`orchestrator/stages.py:149-240`). Invalid plans can become completed workflows.
2. `/health` always reports healthy and never invokes provider health or storage readiness (`api/health.py:19-37`). Docker can mark the service ready while Ollama is unreachable.
3. The synchronous workflow occupies a request/thread for file parsing plus an LLM call. The frontend timeout is exactly 60 seconds while the provider alone may use 60 seconds, guaranteeing client-side timeouts for valid slow work.
4. Upload validation is extension-only. MIME is ignored, and a fake XLSX receives `201`; executed probe: later workflow returned `400 dataset_stage_failed`.
5. The implemented persistence package is not wired into `ApplicationContainer` or API dependencies. Workflows disappear on restart and retention policies never run.
6. Enterprise connectors and plugin contributions are not wired into the workflow or API. `ApplicationContainer.plugin_registry` is an unused `dict`, not `PluginRegistry`.
7. `build_canonical_dataset()` hard-codes `source_type`, loader, format, encoding, and epoch metadata as JSON (`connectors/base.py:107-143`) for SQL, REST, and Parquet sources.
8. Database connectors use `fetchall()` and have no mandatory default row limit (`connectors/database.py:40-56`). `LIMIT` without `ORDER BY` is nondeterministic.
9. REST and Parquet connectors fully materialize responses (`rest.py:69-104`, `parquet.py:58-71`) and have no byte/record/page limits.
10. Provider clients are created for every request instead of being pooled; retry/backoff/circuit-breaking and concurrency controls are absent.
11. Failed workflows are stored, then returned as an error envelope. The workflow ID is only in envelope metadata; the frontend discards it, making retained diagnostics inaccessible.
12. Workflow IDs are deterministic from temporary path, query, renderer, and version. Repeating a query overwrites history rather than creating an execution identity.

## Correctness and robustness findings

- CSV uses one explicit encoding and default dialect only; BOM, delimiter detection, locale, comments, and header-row selection are unsupported.
- Excel assumes the first row is the header and the active sheet is correct. Blank leading rows, title rows, merged headers, hidden sheets, stale formula caches, named tables, `.xls`, and multi-table sheets are unsupported.
- JSON supports only an array of flat objects or an object of equal-length arrays. Nested records, JSON Lines, pagination, and root paths are unsupported.
- Case-sensitive duplicate checking accepts `Revenue` and `revenue`; field resolution later collapses both into one case-folded key.
- Temporal inference accepts ISO formats only and is all-or-nothing. Currency, percent, thousands separators, accounting negatives, localized numbers, and mixed dates become strings or unknown.
- `normalize_scalar` converts non-finite floats and unsupported values to strings, silently changing semantics.
- Categorical statistics retain the complete frequency distribution, despite only five top values being used.
- Relationship discovery performs repeated full-column extraction and potentially quadratic column-pair comparisons.
- `Dataset.source_type` is restricted to file-oriented literals even though connector sources are first-class elsewhere.
- The API serializes `planning_trace`, all raw rows, complete categorical frequency arrays, profile, relationships, and renderer artifacts in one response.
- No cancellation, deadline propagation, idempotency key, job state, backpressure, or bounded executor is present.
- Store cleanup happens only during graceful lifespan shutdown. There is no TTL or capacity eviction while the process is alive.
- `WorkflowContextStore` has no `close`, cap, or deletion; memory grows for the lifetime of a worker.

## Maintainability findings

- Strengths: strong Pydantic boundaries, immutable workflow transitions, structured domain errors, deterministic ordering, registries, strict mypy, and focused unit tests.
- The same data pipeline exists through `DatasetAnalyzer` and connector helpers, but connector-built metadata diverges from file-built metadata.
- Source identity/version strings are duplicated: project `1.0.0`, frontend `0.1.0`, settings default `0.1.0`, and workflow engine default `0.8.0`.
- Transport response payloads are typed as `dict[str, JsonValue]`, forfeiting OpenAPI detail and compile-time schema guarantees.
- Broad exception catching in workflow stages preserves uptime but erases actionable error context for clients and operations.
- Persistence, plugins, connectors, and evaluation look complete in isolation but are islands. Unit completeness masks product incompleteness.

## Verification results

| Check | Result |
|---|---|
| Backend tests | 164 passed, 1 failed; `test_health.py` expected `0.1.0`, runtime `.env` supplied `1.0.0` |
| Ruff lint | Passed |
| Ruff format check | Passed |
| Strict mypy | Passed across 167 source files |
| Targeted fake XLSX | Upload `201`, workflow delayed failure `400` |
| Targeted ghost fields | Completed, validation 100, invalid field references emitted |

## Release recommendation

Do not release publicly. Resolve B-01 through B-04, make validation dataset-aware and gating, introduce bounded asynchronous execution, integrate shared persistence, then rerun the dataset and security test plans.
