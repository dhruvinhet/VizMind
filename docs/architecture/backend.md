# Backend modules

The Python package is rooted at `backend/app` and distributed as
`vizmind-framework`.

| Module | Responsibility |
|---|---|
| `data` | Loading, inference, profiles, relationships, canonical Dataset |
| `models` | Semantic and transport-independent models |
| `providers` | NVIDIA NIM and Ollama LLM adapters |
| `services` | Intent parsing and semantic understanding |
| `planning` | Deterministic chart and encoding search |
| `visualizations` | Discoverable chart plugins, capability detection, validation, scoring, and ranking |
| `constraints` | Validation rules and reports |
| `explanations` | Evidence-based explanation generation |
| `rendering` | Renderer-neutral mapping and Vega-Lite output |
| `orchestrator` | Immutable workflow pipeline and context |
| `api` | Versioned FastAPI transport and temporary uploads |
| `connectors` | Read-only enterprise data connector SDK |
| `persistence` | Storage abstractions, repositories, sessions, retention |
| `plugins` | Installed-package extension SDK and lifecycle |
| `evaluation` | Scenarios, measurements, metrics, reports, exporters |

Public modules can be imported after installing the root package. Domain modules
do not depend on API, frontend, persistence, plugin, or evaluation layers.

For transport contracts see the [REST API guide](../api/rest-api.md). For extension
contracts see the [connector SDK](../developer/connector-sdk.md) and
[plugin SDK](../developer/plugin-sdk.md).
