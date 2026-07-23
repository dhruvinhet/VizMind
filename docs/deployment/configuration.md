# Production configuration

| Variable | Required | Description |
|---|:---:|---|
| `VIZMIND_ENVIRONMENT` | yes | Use `production` in deployed environments |
| `VIZMIND_VERSION` | yes | Framework release reported by health and version endpoints |
| `VIZMIND_LOG_LEVEL` | no | Standard Python log level |
| `VIZMIND_CORS_ORIGINS` | yes | JSON array of trusted Studio origins |
| `VIZMIND_LLM_PROVIDER` | yes | `ollama` or `nvidia` |
| `VIZMIND_LLM_REQUEST_TIMEOUT_SECONDS` | no | Provider request timeout |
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
