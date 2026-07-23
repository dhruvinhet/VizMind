# REST API

The production transport is rooted at `/api/v2`. All responses use a common
envelope with `status`, `data`, `errors`, and `metadata`.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/v2/health` | Framework status, renderers, and stages |
| GET | `/api/v2/version` | Service, API, and framework versions |
| POST | `/api/v2/upload` | Temporary multipart dataset upload |
| POST | `/api/v2/workflow` | Complete workflow execution |
| POST | `/api/v2/query` | Query-oriented workflow alias |
| GET | `/api/v2/workflow/{workflow_id}` | Serialized workflow context |
| GET | `/api/v2/explanation/{workflow_id}` | Explanation artifact |
| GET | `/api/v2/validation/{workflow_id}` | Validation artifact |
| GET | `/api/v2/render/{workflow_id}` | Renderer output artifact |

## Workflow request

The request contains an upload ID, user query, renderer selection, encoding, and
optional Excel sheet. Unknown fields are rejected.

## Errors

- `400` for invalid operations or unsupported inputs.
- `404` for unknown uploads, workflows, or artifacts.
- `422` for Pydantic request validation failures.
- `500` for translated internal failures.

Tracebacks and local filesystem paths are never included. Every response includes
a request ID. CORS origins are configured with `VIZMIND_CORS_ORIGINS`.

Interactive OpenAPI documentation is available at `/docs` when not disabled by
an external gateway.
