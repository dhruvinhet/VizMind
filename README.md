# VizMind

VizMind is a deterministic visualization-intelligence framework and production
studio. It turns structured datasets and natural-language analytical questions
into validated visualization specifications, explanations, and reproducible
research results.

## Capabilities

- Immutable dataset intelligence for CSV, Excel, JSON, SQL, REST, and Parquet.
- Semantic intent parsing with configurable NVIDIA NIM or Ollama providers.
- Deterministic planning, constraint validation, explanation, and Vega-Lite rendering.
- Versioned REST API and responsive React studio.
- Persistence, session management, plugin SDK, and research benchmarking.
- Production containers, CI/CD, release artifacts, and reproducibility tooling.

## Architecture

```text
Data source -> Connector/Dataset -> WorkflowEngine -> Plan -> Validation
            -> Explanation -> RenderableVisualization -> Renderer output
            -> REST API -> VizMind Studio
```

The domain pipeline is immutable. Transport, persistence, plugins, evaluation,
and UI layers consume public interfaces without changing workflow behavior.

Read the [system architecture](docs/architecture/system.md) and
[documentation index](docs/README.md) for the complete design.

## Requirements

- Python 3.12+
- Node.js 22+
- npm 10+
- Docker Engine with Compose v2 for container deployment

## Quick start

Linux or macOS:

```bash
./scripts/setup.sh
source .venv/bin/activate
uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Windows PowerShell:

```powershell
./scripts/setup.ps1
./.venv/Scripts/Activate.ps1
uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

In another terminal:

```bash
cd frontend
npm run dev
```

Open `http://localhost:5173`. API health is available at
`http://localhost:8000/api/v2/health`.

## Verification

```bash
ruff format --check backend
ruff check backend
mypy
pytest backend/tests
cd frontend && npm run test:run && npm run build
```

## Production deployment

Copy `.env.production.example` to `.env.production`, configure the provider and
allowed origin, then run:

```bash
docker compose --env-file .env.production \
  -f docker/compose.production.yml up --build -d
```

See the [production deployment guide](docs/deployment/production.md).

## Reproducible benchmarks

```bash
./scripts/benchmark.sh
```

Windows users can run `./scripts/benchmark.ps1`. Benchmark configuration,
dataset generation, expected outputs, and interpretation are documented in the
[research reproducibility guide](docs/research/reproducibility.md).

## Community and citation

- [Contributing](CONTRIBUTING.md)
- [Code of Conduct](CODE_OF_CONDUCT.md)
- [Security Policy](SECURITY.md)
- [Changelog](CHANGELOG.md)
- [Citation metadata](CITATION.cff)

VizMind is released under the [MIT License](LICENSE).
