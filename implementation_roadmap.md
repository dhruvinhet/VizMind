# VizMind Production Implementation Roadmap

This roadmap consolidates every finding in the companion audits. Complexity uses **S** (≤2 engineer-days), **M** (3–7 days), **L** (1–3 weeks), and **XL** (multi-week/cross-team). Estimates include implementation and focused tests, not organizational review.

## Phase 1 — Critical blockers

### VM-001 — Replace process-local upload/workflow state

- **Severity:** Critical
- **Affected files:** `docker/backend.Dockerfile`, `backend/app/api/dependencies.py`, `backend/app/api/upload.py`, `backend/app/api/workflow.py`, `backend/app/persistence/*`, settings/Compose.
- **Root cause:** `TemporaryUploadStore` and `WorkflowContextStore` are instantiated inside each worker; implemented repositories are not used.
- **Why it happens:** Production starts two workers, and request routing is not sticky or state-aware.
- **How to reproduce:** Upload through the two-worker container, then repeatedly execute/retrieve; a request on another worker returns `upload_not_found`/`workflow_not_found`.
- **Recommended implementation:** Stream uploads to shared object/file storage; store metadata/workflow status in a shared transactional repository; add TTL, capacity, deletion, ownership, unique attempt IDs, and distributed-safe updates. Run one worker only as an explicitly temporary mitigation.
- **Complexity:** XL
- **Dependencies:** VM-002 identity model, VM-003 resource budgets, storage/operations decision.
- **Expected impact:** Eliminates intermittent production failures and enables restart/redeploy recovery and horizontal scale.

### VM-002 — Add authentication, tenant ownership, authorization, and abuse controls

- **Severity:** Critical
- **Affected files:** `backend/app/core/bootstrap.py`, all `backend/app/api/*`, persistence models/repositories, frontend API/session stores, Nginx/Compose.
- **Root cause:** The release intentionally omitted identity and storage ownership.
- **Why it happens:** Upload/workflow IDs are treated as access capability even though they are deterministic/guessable and not secrets.
- **How to reproduce:** Any network client can call semantic/upload/workflow routes or retrieve a known workflow ID without credentials.
- **Recommended implementation:** Introduce OIDC/JWT or managed session authentication; persist tenant/user IDs; enforce authorization on every route; use opaque random resource IDs; add per-user byte/job/provider quotas, rate limits, audit events, session expiry, and a future cookie-CSRF policy.
- **Complexity:** XL
- **Dependencies:** Product identity/provider choice; VM-001 shared storage.
- **Expected impact:** Prevents cross-user data access, compute theft, and uncontrolled provider cost.

### VM-003 — Enforce upload/archive/data resource budgets

- **Severity:** Critical
- **Affected files:** `api/upload.py`, `api/dependencies.py`, `data/loader.py`, `connectors/file.py`, `connectors/parquet.py`, Nginx config, settings.
- **Root cause:** Upload is fully read before validation; parsers have no byte/row/column/cell/decompression limits.
- **Why it happens:** Clean test fixtures made unbounded materialization appear safe.
- **How to reproduce:** Send a very large CSV/JSON or highly compressed XLSX directly to Uvicorn; observe memory/disk/CPU growth. Through Nginx, ordinary >~1 MiB files instead receive 413 due to the implicit default.
- **Recommended implementation:** Define consistent edge/app limits; stream and hash; validate extension + MIME + magic; preflight Office ZIP entry count, expanded bytes, ratio, XML dimensions, encryption and macros policy; enforce rows/columns/cells/string/depth/categories; return `413/415/422` before retention. Add per-tenant quotas and cleanup.
- **Complexity:** L
- **Dependencies:** VM-001 shared upload storage, security policy.
- **Expected impact:** Removes primary memory/ZIP-bomb DoS and fixes inconsistent production uploads.

### VM-004 — Ground semantic fields and plans in the actual dataset

- **Severity:** Critical
- **Affected files:** `services/prompts.py`, `services/field_resolution.py`, `orchestrator/stages.py`, `planning/*`, `constraints/*`, relevant models/tests.
- **Root cause:** Semantic prompt/planner/validator lack schema context; unknown fields are retained.
- **Why it happens:** Architecture treated intent parsing and data intelligence as consecutive but did not define a grounded interface between them.
- **How to reproduce:** Return measures/dimensions `GhostRevenue`/`GhostRegion` for a `Revenue,Region` CSV; workflow completes, validation is 100, spec uses ghost fields.
- **Recommended implementation:** Create stable column IDs and a bounded schema capability profile; enumerate allowed fields/types in the prompt; resolve exact/normalized/synonym matches with explicit ambiguity; reject or clarify unknowns; validate field existence/type for every encoding, aggregation, filter, and sort before planning and rendering.
- **Complexity:** XL
- **Dependencies:** VM-017 inference improvements are helpful but not required for exact existence checks.
- **Expected impact:** Prevents confidently wrong/blank charts and makes AI outputs auditable against data.

### VM-005 — Make constraint errors gate rendering and completion

- **Severity:** Critical
- **Affected files:** `orchestrator/stages.py`, `orchestrator/pipeline.py`, `constraints/validator.py`, API/frontend status handling.
- **Root cause:** `ValidationStage` attaches a report but does not branch/fail on `is_valid=false`.
- **Why it happens:** Validation was designed as reporting rather than an execution gate.
- **How to reproduce:** Inject a plan missing a required axis; validation records errors, but later stages are still attempted and may complete if renderer accepts it.
- **Recommended implementation:** Define policy states (`valid`, `warning`, `blocked`); stop before rendering on errors; retain plan/report/explanation as diagnostic artifacts; return a stable client-actionable status/error; allow an explicit privileged diagnostic override only if required.
- **Complexity:** M
- **Dependencies:** VM-004 dataset-aware constraints, VM-006 job states.
- **Expected impact:** Ensures “completed” means renderable and valid, not merely pipeline-executed.

### VM-006 — Move workflows to bounded asynchronous jobs

- **Severity:** Critical
- **Affected files:** API workflow routes, orchestrator execution, persistence, frontend hooks/pages, Compose.
- **Root cause:** Parsing, profiling, LLM calls, and rendering run synchronously inside one HTTP request.
- **Why it happens:** Prototype API maps execution directly to a `def` endpoint; frontend timeout equals provider timeout.
- **How to reproduce:** Set provider latency near 60 seconds or use a large workbook; Axios times out before total workflow finishes while backend work continues.
- **Recommended implementation:** `POST /workflows` returns `202` + random attempt ID; enqueue with per-tenant concurrency; expose state/stage progress; add cancellation, client disconnect handling, deadlines, retry policy for safe transient provider failures, idempotency keys, backpressure, and overload responses.
- **Complexity:** XL
- **Dependencies:** VM-001/002 storage and ownership; queue/worker choice.
- **Expected impact:** Reliable long-running UX, controlled concurrency, recovery, and observable failures.

### VM-007 — Stop returning/processing complete raw datasets

- **Severity:** Critical
- **Affected files:** `api/serializers.py`, response models, data/profile output, rendering contract, `VisualizationViewer.tsx`, `DatasetOverview.tsx`, `DataTable.tsx`.
- **Root cause:** Workflow serialization exposes the domain snapshot including all rows/frequencies/trace; frontend reinjects all rows into Vega.
- **Why it happens:** No explicit bounded transformation-result or dataset preview resource exists.
- **How to reproduce:** Run a high-row/high-cardinality file; inspect response size and browser allocations from `rowsAsRecords()` and Vega SVG.
- **Recommended implementation:** Add paginated/virtualized preview endpoints; cap samples/top-K/trace; execute aggregation/filter/binning in a backend query layer; return bounded chart-ready data and coverage/truncation metadata; configure compression; remove raw table from default workflow DTO.
- **Complexity:** XL
- **Dependencies:** VM-003 budgets, VM-004 validated fields, VM-006 jobs.
- **Expected impact:** Largest memory/latency reduction across backend, network, and browser; enables million-row sources.

### VM-008 — Implement real liveness/readiness and production gateway policy

- **Severity:** Critical
- **Affected files:** `api/health.py`, provider health, Compose healthchecks, `docker/nginx.conf`, settings, frontend health display.
- **Root cause:** Health always returns `healthy`; gateway relies on defaults.
- **Why it happens:** Capability registration was mistaken for dependency readiness.
- **How to reproduce:** Stop Ollama; backend/Compose remain healthy while workflows fail. Upload > default Nginx body limit; proxy rejects it while backend has no limit.
- **Recommended implementation:** Separate `/live` from `/ready`; readiness checks configuration, queue/shared storage, temp capacity, and provider (with cached/timeout/degraded semantics); configure explicit body/time/proxy-buffer limits matching VM-003/006; surface stale/degraded health accurately.
- **Complexity:** M
- **Dependencies:** VM-001/003/006.
- **Expected impact:** Correct orchestration, fewer false-green deployments, predictable uploads/timeouts.

## Phase 2 — High priority

### VM-009 — Add dataset discovery and robust file ingestion

- **Severity:** High
- **Affected files:** `data/loader.py`, data models, upload API, frontend upload/workspace.
- **Root cause:** First row/active sheet/default CSV dialect are assumed.
- **Why it happens:** Loader contract has only encoding and optional sheet.
- **How to reproduce:** Use a workbook with cover sheet/title row/merged headers, a BOM/semicolon CSV, `.xls`, or formula cells without cached results.
- **Recommended implementation:** Add discovery/preflight for sheets, tables, candidate header rows, encodings/dialects, formulas and warnings; align UI format list; support intentional options or return specific unsupported diagnostics; guarantee workbook closure.
- **Complexity:** L
- **Dependencies:** VM-003 safe preflight.
- **Expected impact:** Converts common real Excel/CSV failures into guided configuration instead of crashes.

### VM-010 — Integrate connectors into application composition and correct provenance

- **Severity:** High
- **Affected files:** `dependencies/container.py`, `orchestrator/context.py`, `orchestrator/stages.py`, `connectors/base.py`, `data/dataset.py`, API/settings.
- **Root cause:** Workflow is path-centric and bypasses `ConnectorRegistry`; connector builder hard-codes JSON lineage.
- **Why it happens:** Connector sprint was added after the frozen file pipeline without a runtime bridge.
- **How to reproduce:** Build a canonical dataset through SQL/REST/Parquet helper; `source_type`, loader, and format are JSON with epoch creation time.
- **Recommended implementation:** Use a typed source/dataset reference; compose connector factory in the container; pass actual source type/metadata/checksum/timestamps; persist secret references; make file analysis one connector path; expose authorized connection-test/schema-preview/workflow selection.
- **Complexity:** XL
- **Dependencies:** VM-001/002, secret manager.
- **Expected impact:** Makes advertised enterprise connectors usable and restores trustworthy lineage.

### VM-011 — Bound and stream database/Parquet connectors

- **Severity:** High
- **Affected files:** `connectors/database.py`, vendor connectors, `connectors/parquet.py`, connector models.
- **Root cause:** `SELECT *`/`fetchall()` and Parquet `read().to_pylist()` materialize all records; `row_limit` is optional.
- **Why it happens:** Connector interface returns a complete `Dataset` rather than batches/query handles.
- **How to reproduce:** Point at a large table/Parquet file with no limit; observe client memory growth. Repeated limited SQL reads can return different rows because there is no order.
- **Recommended implementation:** Require projection/limit; server-side cursors/batches; statement/connect/read timeouts; cancellation; deterministic key/order policy; Parquet row-group/filter pushdown; logical-type handling; pooled connections; TLS/least-privilege defaults.
- **Complexity:** L
- **Dependencies:** VM-007 bounded query/result abstraction, VM-010 integration.
- **Expected impact:** Prevents connector OOM and nondeterministic samples.

### VM-012 — Harden REST connector against SSRF and oversized responses

- **Severity:** High
- **Affected files:** `connectors/rest.py`, `connectors/models.py`, network deployment policy, secret persistence.
- **Root cause:** Arbitrary HTTP(S), followed redirects, unbounded bodies, and denylist redaction.
- **Why it happens:** URL syntax validation is not network authorization.
- **How to reproduce:** Configure loopback/private/link-local/cloud metadata URL or redirect; connector attempts access. Return a huge JSON body; it is fully buffered.
- **Recommended implementation:** Egress proxy/allowlists; resolve and reject forbidden IP ranges at every redirect; cap redirects/bytes/time/records/depth; require JSON content type; add pagination/rate-limit/retry policy; treat headers/query secrets with allowlisted metadata and external references.
- **Complexity:** L
- **Dependencies:** VM-002 authorization, infrastructure egress controls.
- **Expected impact:** Prevents internal network/credential access and REST memory abuse.

### VM-013 — Activate durable persistence, retention, and deletion

- **Severity:** High
- **Affected files:** `persistence/*`, `api/dependencies.py`, container/settings, background maintenance.
- **Root cause:** Tested repositories are never composed; retention never runs.
- **Why it happens:** API introduced separate transient stores.
- **How to reproduce:** Restart app; all workflows vanish. Keep process alive; contexts have no TTL/cap.
- **Recommended implementation:** Select production storage; wire repositories; transactional ownership links; enforce expiry on reads and scheduled cleanup; delete object/file data safely; expose user deletion; define backup/migration/encryption; handle failed/running workflow retention.
- **Complexity:** L
- **Dependencies:** VM-001/002.
- **Expected impact:** Predictable lifecycle, bounded storage, durable workflow URLs, privacy deletion.

### VM-014 — Define plugin trust model and integrate contributions safely

- **Severity:** High
- **Affected files:** `plugins/*`, `dependencies/container.py`, connector/renderer/constraint/workflow registries, deployment docs.
- **Root cause:** `PluginSandbox` is only an API context, while imports/hooks execute in-process; app never consumes contributions.
- **Why it happens:** Interface restriction was conflated with security isolation.
- **How to reproduce:** Install an entry point whose import/hook reads files or opens a network socket; code runs before/within validation.
- **Recommended implementation:** For near term, permit only administrator-installed trusted/signed plugins, rename boundary, scan/pin packages, and integrate at controlled startup. For untrusted plugins use VM-029 out-of-process isolation. Persist lifecycle state and add rollback on failed hooks/activation.
- **Complexity:** L now; XL for isolation
- **Dependencies:** Security/product plugin policy, VM-010 composition.
- **Expected impact:** Removes false security assurance and makes extension behavior operationally controllable.

### VM-015 — Replace generic API dictionaries with versioned DTOs and actionable errors

- **Severity:** High
- **Affected files:** `api/responses.py`, `api/serializers.py`, `api/exceptions.py`, workflow routes, frontend types/error UI.
- **Root cause:** Internal snapshots are directly canonicalized into `dict[str, JsonValue]`.
- **Why it happens:** Transport convenience took priority over stable product contracts.
- **How to reproduce:** Inspect OpenAPI: workflow/artifact shapes are generic; fail a workflow: frontend loses workflow ID/details and cannot offer targeted recovery.
- **Recommended implementation:** Concrete bounded response models; API version/deprecation policy; error taxonomy and correct statuses; preserve request/workflow IDs; field-level recovery; remove hidden legacy aliases; environment policy for OpenAPI; contract/golden tests.
- **Complexity:** L
- **Dependencies:** VM-006/007 resource shapes.
- **Expected impact:** Safer clients, usable OpenAPI, debuggable failures, controlled evolution.

### VM-016 — Make frontend sessions and failure recovery resilient

- **Severity:** High
- **Affected files:** Zustand stores, workflow hooks/services, upload/workspace/detail pages, visualization component.
- **Root cause:** All client state is in memory and error flows show only one generic message.
- **Why it happens:** UI was built for one uninterrupted happy-path session.
- **How to reproduce:** Upload, reload, or open workflow link in another tab; active context/history is lost. Trigger Vega error then swap output; error state remains.
- **Recommended implementation:** Persist only safe session/resource IDs, reconcile with server, restore job status, retain diagnostic IDs, clear Vega errors per render, add retry/cancel/progress/offline states, reset file input, support sheet/options, and use error boundaries.
- **Complexity:** L
- **Dependencies:** VM-001/006/015 contracts.
- **Expected impact:** Reliable user journeys across reloads, failures, and long work.

### VM-017 — Improve semantic type inference and data-quality diagnostics

- **Severity:** High
- **Affected files:** `data/inference.py`, `data/profile.py`, `data/statistics.py`, schemas/UI.
- **Root cause:** Strict all-or-nothing parsing and a small structural type vocabulary.
- **Why it happens:** Determinism was implemented as minimal ISO/Python parsing without confidence/coercion records.
- **How to reproduce:** Use `$1,234.50`, `12%`, `31/12/2025`, yes/no, UUID/SKU/ZIP, or one dirty value in a numeric column; semantic role becomes string/unknown.
- **Recommended implementation:** Locale/policy-aware parse candidates; confidence and invalid examples; raw + normalized values; currency/percentage/ordinal/geographic/text/duration units; robust identifiers; all-null/mixed warnings; Unicode/header normalization and case-fold collision rejection.
- **Complexity:** XL
- **Dependencies:** Product locale/coercion policy.
- **Expected impact:** Better unseen-dataset comprehension and fewer wrong chart roles.

### VM-018 — Add dataset-aware visualization quality rules and safe fallbacks

- **Severity:** High
- **Affected files:** `planning/*`, `constraints/*`, explanations, evaluation goldens.
- **Root cause:** Chart heuristics use only task and LLM-declared measure/dimension counts.
- **Why it happens:** Cardinality/range/null/sample/statistical context is absent.
- **How to reproduce:** Request pie for thousands of categories, line over unordered text, scatter over nonnumeric fields, or composition with negative values.
- **Recommended implementation:** Use capability profile for cardinality, type, null coverage, signs, mark count, order, discreteness, additive semantics; preserve query order/salience; choose bounded alternatives/table; require clarification when multiple bindings are plausible; calibrate confidence and explain dataset evidence.
- **Complexity:** XL
- **Dependencies:** VM-004/017 and labeled dataset plan.
- **Expected impact:** Material improvement in chart correctness, legibility, and explanation honesty.

## Phase 3 — Medium priority

### VM-019 — Replace repeated Python scans with a columnar, incremental analysis engine

- **Severity:** Medium
- **Affected files:** `data/loader.py`, `dataset.py`, `profile.py`, `statistics.py`, `relationships.py`, connector interface.
- **Root cause:** Tuple-backed rows and repeated `column_values()` extraction/sorting/sets.
- **Why it happens:** Immutability was implemented with fully materialized Python objects.
- **How to reproduce:** Benchmark 100/500 columns, high cardinality, or 1M rows; CPU/RSS grow sharply.
- **Recommended implementation:** Arrow/Polars batches; one-pass aggregates; approximate distinct/top-K/quantiles; bounded samples; relationship sampling/indexing; avoid rereads; define exact-versus-approximate metadata.
- **Complexity:** XL
- **Dependencies:** VM-003/007 budgets and result contracts.
- **Expected impact:** Orders-of-magnitude scale improvement and predictable memory.

### VM-020 — Add production observability and SLOs

- **Severity:** Medium
- **Affected files:** middleware/logging, orchestrator stages, providers/connectors/storage, deployment.
- **Root cause:** Only request duration/status logs exist; no stage/resource/provider metrics.
- **Why it happens:** No operational model or SLO was defined.
- **How to reproduce:** Diagnose a slow workflow from current logs; dataset/LLM/planning/render timings and sizes are unavailable.
- **Recommended implementation:** Structured logs with actor/resource IDs and redaction; OpenTelemetry traces; stage timers; queue/provider/storage/connectors metrics; bytes/rows/cells/response/RSS; dashboards/alerts; health degradation; audit event retention; SLOs/error budgets.
- **Complexity:** L
- **Dependencies:** VM-002/006 job/identity.
- **Expected impact:** Faster incident diagnosis, capacity planning, and safe public operations.

### VM-021 — Establish production system, security, and data regression gates

- **Severity:** Medium
- **Affected files:** `.github/workflows/*`, backend/frontend tests, Docker, research datasets.
- **Root cause:** Tests emphasize isolated intended behavior and do not boot the actual distributed stack.
- **Why it happens:** No adversarial/system test strategy or coverage gate.
- **How to reproduce:** Current 164 passing backend tests coexist with multi-worker and ghost-field blockers.
- **Recommended implementation:** Compose E2E through Nginx/two workers; auth/tenant/limits; schema hallucination negatives; fault injection; real DB/REST/Parquet integration; property/fuzz loader tests; Playwright/axe/visual regression; coverage thresholds; stress gates; release workflow depends on successful CI.
- **Complexity:** XL (incremental)
- **Dependencies:** Each functional fix; test infrastructure.
- **Expected impact:** Prevents recurrence and makes release evidence representative.

### VM-022 — Harden supply chain and browser/HTTP policy

- **Severity:** Medium
- **Affected files:** Python dependency management, package lock, Dockerfiles, Nginx, GitHub Actions, release workflow.
- **Root cause:** Broad Python ranges, mutable tags, and no security artifact pipeline.
- **Why it happens:** Buildability rather than reproducibility/provenance was targeted.
- **How to reproduce:** Rebuild at different dates and resolve different dependencies; inspect absent CSP/HSTS and scan jobs.
- **Recommended implementation:** Locked hashed Python dependencies; renovate/dependabot; dependency review, pip/npm audit, secret/SAST/CodeQL, license/SBOM/container scans; digest/SHA pins; minimal images; signed artifacts/SLSA provenance; CSP/HSTS/Permissions-Policy; document TLS ingress.
- **Complexity:** L
- **Dependencies:** Security/operations policy.
- **Expected impact:** Reproducible builds, reduced supply-chain/browser attack risk.

### VM-023 — Unify version/configuration and remove environment-dependent tests

- **Severity:** Medium
- **Affected files:** `pyproject.toml`, `frontend/package.json`, `config/settings.py`, `orchestrator/engine.py`, `.env*`, tests, Docker/release.
- **Root cause:** Defaults are duplicated (`1.0.0`, `0.1.0`, `0.8.0`) and tests load local `.env`.
- **Why it happens:** Each sprint/module introduced a local version source.
- **How to reproduce:** Run backend suite in repository with current `.env`; health test fails expecting `0.1.0` while runtime returns `1.0.0`.
- **Recommended implementation:** Generate version from package/build metadata; inject into frontend/image; isolate tests with explicit settings and no developer `.env`; validate production config; rebuild rather than reuse stale virtual environments.
- **Complexity:** M
- **Dependencies:** Release process choice.
- **Expected impact:** Reproducible tests and trustworthy health/artifact versioning.

### VM-024 — Complete accessibility and responsive data UX

- **Severity:** Medium
- **Affected files:** `AppShell`, feedback/UI components, tables, visualization/detail pages, CSS/tests.
- **Root cause:** Prototype styling lacks formal accessibility/large-data interaction design.
- **Why it happens:** No axe/keyboard/screen-reader or responsive regression gates.
- **How to reproduce:** Navigate keyboard-only; loading focus/announcement, sidebar close label, table captions/scopes, and chart text alternative are incomplete.
- **Recommended implementation:** Skip links/landmarks; labeled icon buttons; `aria-busy/status`; focus management; accessible chart summary and data alternative; table semantics/virtualization; reduced motion; contrast/zoom/reflow tests; automated axe + manual SR matrix.
- **Complexity:** L
- **Dependencies:** VM-007 bounded data, VM-016 state.
- **Expected impact:** WCAG-aligned experience and better usability for all users.

### VM-025 — Make evaluation measure truth, not internal completeness

- **Severity:** Medium
- **Affected files:** `evaluation/*`, `research/*`, CI.
- **Root cause:** Validity checks nonempty internally valid artifacts; explanations are scored by presence; connector data is loaded twice.
- **Why it happens:** No labeled expected outcomes or integrated dataset execution handle.
- **How to reproduce:** A consistently wrong field binding can score repeatable; planning/validation/render timings remain `None`.
- **Recommended implementation:** Labeled expected field bindings/accepted chart sets/aggregates; factual explanation checks; record provider/model/prompt/schema versions; stage timings/RSS/native memory/response bytes; avoid double load; warm-ups/statistics/regression thresholds; provider-isolated and end-to-end modes.
- **Complexity:** XL
- **Dependencies:** VM-004/018, dataset plan.
- **Expected impact:** Meaningful AI/data quality release gates instead of consistency theater.

### VM-026 — Formalize privacy, deletion, and provider data policy

- **Severity:** Medium
- **Affected files:** upload/persistence/provider/frontend consent and documentation.
- **Root cause:** Dataset bytes and queries have no classification, retention, deletion SLA, or provider policy.
- **Why it happens:** Temporary local processing was assumed sufficient.
- **How to reproduce:** Ask when a specific upload is deleted, where query text is sent, or prove deletion; runtime cannot answer/audit reliably.
- **Recommended implementation:** Data inventory/classification; encryption in transit/at rest; explicit TTL/delete and audit proof; provider consent/region/retention controls; DLP/redaction options; minimize browser/raw data; backup deletion semantics and privacy documentation.
- **Complexity:** XL organizational + L engineering
- **Dependencies:** VM-001/002/013.
- **Expected impact:** Enterprise/privacy readiness and reduced sensitive-data exposure.

## Phase 4 — Improvements

### VM-027 — Deliver the AI-first three-pane Studio redesign

- **Severity:** Low / product improvement
- **Affected files:** frontend routes/layout/features/stores and API view models.
- **Root cause:** Current UI is a linear prototype around one upload and one result.
- **Why it happens:** No durable workspace/conversation/inspector model.
- **How to reproduce:** Compare common tasks—switch dataset, clarify fields, compare result versions, inspect assumptions, refine a chart—with current navigation; each is absent or cumbersome.
- **Recommended implementation:** Data workspace + conversational canvas + inspector; schema suggestions; clarification cards; stage timeline; result cards with coverage/validation/alternatives; searchable lineage; refine/export/share after authorization; design system and usability research.
- **Complexity:** XL
- **Dependencies:** Stable VM-006/007/015 contracts and VM-016 sessions.
- **Expected impact:** Modern, explainable workflow comparable to leading AI productivity tools.

### VM-028 — Expand safe visualization and analytical capabilities

- **Severity:** Low / future
- **Affected files:** planning, constraints, rendering, frontend controls, evaluation labels.
- **Root cause:** Eight basic chart families and simple encodings cannot cover common domains.
- **Why it happens:** Initial planner vocabulary was intentionally narrow.
- **How to reproduce:** Ask for geographic, box/violin, heatmap, KPI, area, forecast interval, faceting, or uncertainty; system falls back or misrepresents.
- **Recommended implementation:** Add capabilities only with dataset-aware rules, bounded transformation semantics, renderer/accessibility support, and labeled tests; include uncertainty and statistical caveats.
- **Complexity:** XL incremental
- **Dependencies:** VM-004/018/025.
- **Expected impact:** Broader analytical usefulness without increasing hallucination risk.

### VM-029 — Isolate untrusted plugins out of process

- **Severity:** Low if plugins remain admin-trusted; Critical if marketplace/untrusted plugins are enabled
- **Affected files:** plugin loader/sandbox/manager, deployment, registries/RPC.
- **Root cause:** Python extension code shares backend privileges.
- **Why it happens:** In-process interfaces cannot enforce capabilities.
- **How to reproduce:** A plugin import or hook can access environment/files/network.
- **Recommended implementation:** Signed package policy; separate worker/container identity; read-only filesystem, no secrets, egress deny, seccomp/capabilities, CPU/RAM/time quotas, narrow versioned RPC, schema validation, kill/restart, audit, compatibility certification.
- **Complexity:** XL
- **Dependencies:** Plugin product strategy and VM-014 trusted integration.
- **Expected impact:** Safe ecosystem expansion.

### VM-030 — Add internationalization, units, theme, and collaborative lifecycle

- **Severity:** Low
- **Affected files:** frontend formatting/design system, inference schema, persistence/collaboration APIs.
- **Root cause:** Formatting assumes browser locale but analytical semantics have no locale/unit/timezone model.
- **Why it happens:** Single-user prototype scope.
- **How to reproduce:** Use localized currency/date/RTL content or collaborate/share; semantics and presentation are inconsistent or unavailable.
- **Recommended implementation:** Locale/timezone/unit policy from ingestion through chart; i18n/RTL and accessible themes; only then add durable sharing/comments/version comparison under tenant authorization.
- **Complexity:** XL
- **Dependencies:** VM-002/013/017/027.
- **Expected impact:** Global usability and controlled team workflows.

## Recommended phase exit gates

- **Phase 1:** Two-worker Compose E2E passes; auth/ownership active; malicious/oversized uploads rejected; ghost fields impossible; invalid plans never render; bounded async job and response contracts enforced.
- **Phase 2:** Real file/connector corpus passes; provenance is accurate; SSRF/TLS controls verified; persistence survives restart; frontend recovers jobs/sessions; dataset-aware chart accuracy baseline agreed.
- **Phase 3:** System/security/a11y/performance CI gates pass; locked/scanned/signed release; observable SLOs; evaluation uses labeled truth.
- **Phase 4:** Product improvements ship only behind the same accuracy, accessibility, privacy, and scale gates.
