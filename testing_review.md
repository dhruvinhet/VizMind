# VizMind Testing Audit

## Verification summary

| Gate | Result on 2026-07-23 |
|---|---|
| Backend pytest | 165 collected: 164 passed, 1 failed |
| Failure | `/api/v1/health` expected version `0.1.0`; `.env` supplied `1.0.0` |
| Ruff lint | Passed |
| Ruff format | Passed (adapter intentionally excluded by CI) |
| Strict mypy | Passed for 167 source files |
| Frontend Vitest | 5 files, 10 tests, all passed |
| Frontend production build | Passed |
| npm production advisory audit | 0 known vulnerabilities at audit time |

The checked-in `.venv` was unusable because its launcher references a missing Python installation. A temporary clean environment was required. `.venv` is ignored, but local setup/reproducibility documentation should make rebuilding it routine.

## What is tested well

- Backend model validation, immutability, deterministic ordering, structured error types, and registry duplicate handling.
- Small CSV/XLSX/JSON happy paths and several malformed file cases.
- Symbolic planning rules, constraints, explanation formatting, rendering mappings, orchestration ordering/failure preservation.
- In-memory/SQLite persistence units, migrations, retention, connector secret references.
- Plugin manifest/interface/lifecycle units.
- API envelopes, request IDs, main happy-path endpoints, exception translation.
- Packaging metadata, documentation links, CI YAML shape, research smoke output.

## Critical gaps that allowed current defects

1. No two-worker/real Nginx end-to-end test, so per-process upload/workflow state passed all tests.
2. No test asserting every planned/rendered/filter/sort/aggregate field exists in the dataset. One test explicitly expects unknown semantic fields to be preserved, but no downstream dataset-aware check follows.
3. No invalid-validation pipeline test asserting rendering is blocked.
4. No upload byte-size, decompression-bomb, MIME/signature, 413/415, quota, or concurrent upload test.
5. No large response/preview contract test; tests normalize complete raw datasets as acceptable.
6. No authentication/authorization/tenant isolation tests because those controls do not exist.
7. No readiness test with an unavailable LLM; health is asserted healthy without dependency checks.
8. No timeout/cancellation/retry/backpressure/idempotency tests.
9. No restart/reload/redeployment recovery test.
10. No connector-to-main-workflow integration test; connector and workflow are tested as separate products.

## Data test gaps

- CSV: BOM, semicolon/tab delimiters, escaped/multiline extremes, large fields, encodings beyond a basic invalid case, case-equivalent headers.
- Excel: multiple/hidden sheets, merged cells, blank/title rows, named tables, formulas with/without caches, date systems, `.xls`, encrypted/corrupt/zip-bomb workbooks.
- JSON: JSONL, nested data, deep nesting, huge tokens, heterogeneous objects, Unicode-normalized duplicate keys.
- Parquet: nested/logical types, multiple row groups, selected missing columns, corrupted footer, very large data.
- SQL: no live Postgres/MySQL/SQL Server containers, TLS/auth/read-only enforcement, timeouts, paging, deterministic limits, connection loss.
- REST: no redirects to private hosts, pagination, rate limits, oversized/chunked body, DNS changes, invalid content type.
- Inference: locale numbers, currency, percentages, leading-zero IDs, UUID/SKU/postcodes, mixed/ambiguous dates, all-null columns, infinities, extreme numeric magnitudes.

## Frontend test gaps

Only ten tests cover route smoke, store basics, query submit, basic service mapping, and one health hook. Missing:

- upload component success/failure/drag/drop/type/size/progress/retry;
- workspace full flow and navigation;
- workflow detail loading/error/invalid/partial states;
- real Vega embed and error reset;
- large/wide dataset rendering behavior;
- session reload, back/forward, direct links, multi-tab behavior;
- API timeout/offline/413/422/500/503 errors;
- keyboard, focus, screen reader, contrast, reduced motion, responsive layouts;
- XSS-shaped filenames, fields, values, queries, explanations, and specs;
- browser E2E against production Compose.

## Evaluation-framework gaps

- Synthetic scenarios are only eight clean profiles; “large” is 10,000 rows.
- Correctness is structural: a nonempty renderer output plus valid symbolic report, not comparison to expected chart/data.
- Explanation completeness checks presence, not factual grounding.
- No labeled expected fields, task, chart ranking, filters, aggregates, or result data.
- Repeatability can be perfect for consistently wrong outputs.
- No model/provider/version/prompt fingerprint is recorded in results.
- No statistical comparison, confidence intervals, warm-up, environment fingerprint, or regression threshold.
- Connector load and workflow reload the source separately.

## CI/release gaps

- No coverage collection or threshold.
- No dependency review, Python/Node audit, secret scan, SAST, CodeQL, container scan, SBOM, license policy, or provenance signing.
- Dependencies are broad ranges with no Python lock/hash file; base/action tags are mutable.
- Release workflow builds/releases without depending on the full CI workflow and does not run tests itself.
- Container job builds images but does not boot the stack and exercise uploads/workflows through Nginx.
- No Windows test despite setup scripts and current local environment; no multi-version compatibility matrix.
- No flaky-test detection or deterministic provider fixture in the release benchmark beyond injected unit doubles.

## Recommended test program

### Phase 1 release gates

- Production Compose E2E through Nginx with at least two backend workers.
- Schema-grounding negative tests using nonexistent/wrong-type fields.
- Invalid plan must not render.
- Upload/content/size/archive security suite.
- Auth/tenant isolation and rate-limit suite after controls exist.
- API contract snapshots and maximum response-size assertions.

### Phase 2 robustness

- Property-based/fuzz tests for loaders, intent JSON, filters, identifiers, serializers, and migrations.
- Real connector integration matrix using disposable services.
- Browser E2E with Playwright plus axe and keyboard-only paths.
- Fault injection: LLM timeout/malformed output, storage outage, worker restart, client disconnect, full disk, partial REST/DB reads.

### Phase 3 quality and scale

- Golden labeled dataset/query set from `dataset_test_plan.md` with expected accepted chart set and field bindings.
- 1M-row/500-column/stress/concurrency benchmarks with RSS and response-size thresholds.
- Visual regression for supported charts and responsive breakpoints.
- Model calibration and cross-provider regression reports.

## Testing score

**58/100 for isolated engineering units; 25/100 for production/system assurance.** The suite validates intended internals well but rarely challenges product boundaries.
