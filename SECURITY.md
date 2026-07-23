# Security Policy

## Supported versions

Security fixes are provided for the latest `1.x` release.

## Reporting a vulnerability

Do not open a public issue. Use GitHub private vulnerability reporting for this
repository. Include affected version, reproduction steps, impact, and any
suggested mitigation. Maintainers will acknowledge a complete report within
seven days and coordinate disclosure after a fix is available.

## Operational guidance

- Never commit provider keys, database passwords, tokens, or production `.env` files.
- Use secret references for persisted connector credentials.
- Run containers with the production Compose security options.
- Restrict CORS to trusted origins and terminate TLS at a trusted reverse proxy.
- Treat installed plugins as trusted code; the lightweight sandbox is not process isolation.

See [production configuration](docs/deployment/configuration.md) for hardening details.
