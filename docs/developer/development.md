# Developer guide

## Bootstrap

Run `scripts/setup.sh` on Linux/macOS or `scripts/setup.ps1` on Windows. The
scripts create `.venv`, install the editable Python package with development
dependencies, and run `npm ci` in `frontend`.

## Backend verification

```bash
ruff format --check backend
ruff check backend
mypy
pytest backend/tests
```

## Frontend verification

```bash
cd frontend
npm run test:run
npm run build
```

## Design constraints

- Preserve immutable models and stage ordering.
- Keep routers free of business logic.
- Do not persist secret values.
- Add public interfaces instead of importing private attributes.
- Keep benchmark instrumentation outside domain modules.
- Add deterministic tests and documentation with each change.

The pull-request process and contribution standards are in
[CONTRIBUTING.md](../../CONTRIBUTING.md).
