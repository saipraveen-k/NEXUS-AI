# API reference

Base path: **`/api/v1`**. The interactive OpenAPI UI is served at `/api/docs` outside production.

## Conventions

- JSON request and response bodies; Pydantic schemas validate both directions.
- Every error uses one envelope:

```json
{ "error": { "code": "not_found", "message": "Not Found", "request_id": "…", "details": null } }
```

- `X-Request-ID` is echoed on every response. Include it when reporting problems.

## Endpoints implemented

### `GET /api/v1/health`: liveness

Returns 200 while the process is up. Makes no dependency calls.

```json
{
  "status": "ok",
  "service": "NEXUS AI API",
  "version": "0.1.0",
  "environment": "development",
  "timestamp": "…"
}
```

### `GET /api/v1/health/ready`: readiness

Checks PostgreSQL, the `vector` extension and Redis, each with a timeout
(`HEALTH_CHECK_TIMEOUT_SECONDS`). Returns **200** when every component is `ok` and **503**
otherwise, with the same body shape. `Cache-Control: no-store`.

```json
{
  "status": "ready",
  "checked_at": "…",
  "components": [
    { "name": "postgres", "status": "ok", "latency_ms": 2.1, "detail": null, "version": "17.6" },
    { "name": "pgvector", "status": "ok", "latency_ms": null, "detail": null, "version": "0.8.1" },
    { "name": "redis", "status": "ok", "latency_ms": 0.8, "detail": null, "version": "8.2.1" }
  ]
}
```

The TypeScript mirror of these schemas is in `packages/shared-types/src/health.ts`.

## Planned endpoint groups

`/users/me`, `/organizations`, `/agents`, `/tasks`, `/runs`, `/approvals`, `/knowledge`,
`/integrations`, `/audit-logs`, `/usage`, `/settings`. These are documented here as each ships.
