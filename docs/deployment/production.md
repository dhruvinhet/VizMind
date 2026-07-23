# Production deployment

## Container deployment

1. Copy `.env.production.example` to `.env.production`.
2. Set the trusted public CORS origin and semantic provider configuration.
3. Start the production stack:

```bash
docker compose --env-file .env.production \
  -f docker/compose.production.yml up --build -d
```

The frontend listens on `VIZMIND_HTTP_PORT` (default `8080`) and proxies `/api/`
to the internal backend. The backend is not published directly by production
Compose.

## Health checks

- Backend: `GET /api/v2/health`
- Frontend: `GET /`
- Inspect: `docker compose -f docker/compose.production.yml ps`

Place a TLS-terminating ingress or reverse proxy in front of the frontend. Restrict
network access to database and provider endpoints. Store `.env.production` outside
source control and use the deployment platform's secret facility.

## Shutdown and upgrade

```bash
docker compose --env-file .env.production \
  -f docker/compose.production.yml down
```

Build immutable tagged images in the release workflow before production rollout.
See the [configuration reference](configuration.md) for all variables.
