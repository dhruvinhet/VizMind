# Contributing to VizMind

Thank you for improving VizMind. Contributions must preserve deterministic,
immutable domain behavior and maintain clear boundaries between layers.

## Development workflow

1. Read the [developer guide](docs/developer/development.md).
2. Create a focused branch from `main`.
3. Run `scripts/setup.sh` or `scripts/setup.ps1`.
4. Add tests for every behavior change.
5. Run the backend and frontend verification commands from the root README.
6. Open a pull request describing scope, evidence, risks, and compatibility.

## Standards

- Python 3.12, strict mypy, Ruff, Black-compatible formatting, and pytest.
- TypeScript strict mode, Vitest, and production Vite builds.
- No secrets, generated benchmark results, or local datasets in commits.
- Public extension points are preferred over changes to frozen domain modules.
- Documentation and research claims require reproducible evidence.

Report vulnerabilities privately according to the [security policy](SECURITY.md).
Participation is governed by the [Code of Conduct](CODE_OF_CONDUCT.md).
