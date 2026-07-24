# VizMind REST API Audit

## Verdict

The `/api/v2` envelope and exception translation are consistent, but the API is unsafe for public traffic and incompatible with the declared two-worker production runtime. It exposes synchronous, unbounded, unauthenticated work and returns the complete dataset in every workflow payload.

## Endpoint findings

| Endpoint | Finding |
|---|---|
| `GET /health` | Liveness only masquerading as readiness; does not check LLM, shared storage, disk/tmp capacity, or dependencies |
| `GET /version` | Correct envelope, but version sources conflict across settings/package/frontend/tests |
| `POST /upload` | Complete read into RAM; no size/quota/signature/content validation; extension only; deterministic content ID |
| `POST /workflow` / `query` | Long synchronous work; no cancellation/job model/idempotency/rate limit; returns huge context |
| `GET /workflow/{id}` | No ownership/auth; per-worker cache; no pagination/projection/ETag/expiry |
| Artifact GETs | Duplicate data already returned in workflow; no auth/cache policy; per-worker failures |
| `/api/v1/semantic/parse` | Different unwrapped error/success contract remains publicly exposed; provider-use abuse surface |

## Validation and status codes

- Pydantic correctly forbids extra request fields and validates identifier shapes.
- `encoding` accepts any nonempty string and fails only during parsing.
- `sheet_name` may be empty/whitespace and fails later as corrupted Excel.
- Upload `content_type` is accepted but unused.
- Invalid file content returns `201 Created`; parsing errors are delayed until workflow. Executed probe confirmed fake XLSX behavior.
- Data-stage failures become `400`, while semantic/planning/rendering failures become `500`. Provider timeout/unavailability should use stable `502/503/504` semantics, not a generic workflow 500.
- Workflow execution returns `200` even for a newly created retained resource; a background design should return `202` and status URL.
- Validation errors in a plan do not change status because the pipeline completes.
- `_raise_workflow_failure` assumes a failed context has at least one error; injected/custom engines can cause an index error.

## Serialization and OpenAPI

- `WorkflowData.workflow` and artifact payloads are generic dictionaries, so OpenAPI cannot document their real schema.
- `serialize_workflow_context` excludes paths/events but includes raw rows, full profiles/frequencies, relationships, planning trace, and all artifacts.
- Separate artifact endpoints duplicate the already embedded artifacts.
- No response-size budget, preview limit, compression configuration, pagination, sparse field selection, or download endpoint exists.
- V1 compatibility routes for upload/workflow are hidden from OpenAPI but remain live, increasing undocumented attack and maintenance surface.
- OpenAPI/docs are enabled in all environments.

## Reliability and concurrency

- Two workers have unrelated uploads/workflows. This is a deterministic architecture defect, not an occasional cache miss.
- In-memory workflow retention has no cap or TTL and cannot survive restart/deploy.
- Deterministic IDs cause identical invocations to overwrite rather than represent separate attempts.
- No distributed lock prevents concurrent writes for the same ID.
- No overload response (`429/503`), queue depth, per-user concurrency, or deadline propagation exists.
- Frontend timeout is 60 seconds, equal to the LLM request timeout and shorter than total workflow time.

## Security and HTTP behavior

- No authentication, authorization, tenant scope, CSRF strategy, quota, or rate limiting.
- CORS enables credentials with all methods/headers; safe only if origins are rigorously configured and authentication semantics are defined.
- Request IDs are safely character-constrained.
- Unexpected errors are logged with tracebacks and returned as a generic message, which is good, but logs need redaction/retention controls.
- No request body limits at app level. Default Nginx `client_max_body_size` is approximately 1 MiB because it is not configured, so production rejects many normal Excel files while direct backend access is unbounded.
- No security response headers on API responses at the application layer; ingress assumptions are undocumented.

## Recommended contract

1. `POST /uploads` streams to shared object storage, validates limits/content, returns an owned upload resource and discovery metadata.
2. `POST /workflows` validates ownership and returns `202` with a unique attempt ID.
3. `GET /workflows/{id}` returns status and bounded summaries; datasets use preview/profile endpoints with pagination.
4. Errors use stable codes and appropriate `400/401/403/404/409/413/415/422/429/502/503/504` statuses.
5. Readiness and liveness are separate. Readiness checks provider configuration/connectivity, shared storage, and queue capability.
6. Generate concrete Pydantic response models and lock the OpenAPI contract with compatibility tests.
7. Deprecate/remove undocumented V1 aliases before public release.
