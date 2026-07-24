# Production configuration

| Variable | Required | Description |
|---|:---:|---|
| `VIZMIND_ENVIRONMENT` | yes | Use `production` in deployed environments |
| `VIZMIND_VERSION` | yes | Framework release reported by health and version endpoints |
| `VIZMIND_LOG_LEVEL` | no | Standard Python log level |
| `VIZMIND_CORS_ORIGINS` | yes | JSON array of trusted Studio origins |
| `VIZMIND_LLM_PROVIDER` | yes | `ollama` or `nvidia` |
| `VIZMIND_LLM_REQUEST_TIMEOUT_SECONDS` | no | Provider request timeout |
| `VIZMIND_DATA_DIRECTORY` | yes | Writable durable SQLite/upload volume; `/var/lib/vizmind` in Compose |
| `VIZMIND_MAX_UPLOAD_BYTES` | no | Maximum compressed/source upload bytes; proxy default is aligned to 25 MiB |
| `VIZMIND_MAX_DATASET_ROWS` | no | Maximum rows materialized by file workflows |
| `VIZMIND_MAX_DATASET_COLUMNS` | no | Maximum accepted source columns |
| `VIZMIND_MAX_DATASET_CELLS` | no | Maximum rows × columns admitted |
| `VIZMIND_MAX_CELL_CHARACTERS` | no | Maximum characters in one text cell |
| `VIZMIND_MAX_XLSX_ENTRIES` | no | Maximum Office ZIP entries |
| `VIZMIND_MAX_XLSX_EXPANDED_BYTES` | no | Maximum total expanded Office ZIP bytes |
| `VIZMIND_MAX_XLSX_COMPRESSION_RATIO` | no | Maximum Office ZIP expansion ratio |
| `VIZMIND_MAX_CONCURRENT_WORKFLOWS` | no | Per-instance workflow admission capacity |
| `VIZMIND_UPLOAD_TTL_SECONDS` | no | Upload/file retention duration |
| `VIZMIND_WORKFLOW_TTL_SECONDS` | no | Completed/failed workflow retention duration |
| `VIZMIND_HEALTH_CHECK_TIMEOUT_SECONDS` | no | Provider readiness-check deadline |
| `VIZMIND_NVIDIA_API_KEY` | NVIDIA only | Secret NIM credential |
| `VIZMIND_NVIDIA_BASE_URL` | no | NVIDIA API base URL |
| `VIZMIND_NVIDIA_MODEL` | no | NVIDIA model identifier |
| `VIZMIND_OLLAMA_BASE_URL` | Ollama only | Ollama service URL |
| `VIZMIND_OLLAMA_MODEL` | no | Ollama model identifier |
| `VIZMIND_HTTP_PORT` | no | Published frontend port; default `8080` |

Values are documented in `.env.production.example`. Never commit the populated
file. Connector credentials belong in external secret providers and persisted
configurations contain secret references only.

The frontend build uses `/api/v2` by default and Nginx proxies all `/api/` paths to
the backend service.

`/api/v2/live` reports process liveness. `/api/v2/ready` and the compatibility
`/api/v2/health` endpoint verify storage and the selected semantic provider.
Production runs one embedded worker because SQLite and the in-process admission
controller are not distributed coordination systems. Use an external database,
object store, and job queue before horizontally scaling the backend.

The included deployment is suitable only for a trusted/private network. Public or
multi-tenant exposure requires an external identity gateway, tenant ownership,
authorization, per-tenant quotas, and an audit trail; no identity provider is
selected by the repository, so the application deliberately does not invent one.
