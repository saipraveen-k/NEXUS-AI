# Development setup

## Prerequisites

| Tool           | Version | Notes                                                                         |
| -------------- | ------- | ----------------------------------------------------------------------------- |
| Node.js        | ≥ 22    | jsdom is pinned to 29.x so tests run on Node 22.14; newer jsdom needs ≥ 22.22 |
| pnpm           | 12.x    | `npm i -g pnpm` (or Corepack, if it can write to your Node directory)         |
| Python         | 3.12    | `uv python install 3.12`                                                      |
| uv             | ≥ 0.9   | Python package and environment manager                                        |
| Docker Desktop | recent  | Runs PostgreSQL 17 + pgvector and Redis 8                                     |

## 1. Configure the environment

```bash
cp .env.example .env
```

`.env` is git-ignored. The defaults work for local development. **Never** put production secrets in
`.env.example`. The API reads the repo-root `.env`; an optional `apps/api/.env` overrides it.

| Variable                       | Used by | Purpose                                                   |
| ------------------------------ | ------- | --------------------------------------------------------- |
| `DATABASE_URL`                 | API     | PostgreSQL URL (`postgresql+psycopg://…`). **Required.**  |
| `REDIS_URL`                    | API     | Redis URL. **Required.**                                  |
| `CORS_ALLOWED_ORIGINS`         | API     | Comma-separated browser origins                           |
| `HEALTH_CHECK_TIMEOUT_SECONDS` | API     | Per-dependency timeout for readiness checks               |
| `LOG_LEVEL`, `LOG_JSON`        | API     | Structured logging                                        |
| `API_INTERNAL_URL`             | Web     | Server-side address of the API for the `/api/v1/*` proxy  |
| `POSTGRES_*`, `*_PORT`         | Compose | Container credentials and host ports (bound to 127.0.0.1) |

## 2. Install dependencies

```bash
pnpm install
cd apps/api && uv sync && cd ../..
```

## 3. Start infrastructure

```bash
pnpm infra:up          # docker compose up -d postgres redis
docker compose ps      # both should report (healthy)
pnpm db:migrate        # alembic upgrade head → enables vector + pgcrypto
```

## 4. Run the apps

```bash
pnpm dev                              # both, via Turbo
pnpm --filter @nexus/web dev          # web only  → http://localhost:3000
pnpm --filter @nexus/api dev          # API only  → http://localhost:8000
```

- API docs (non-production only): http://localhost:8000/api/docs
- Liveness: `curl http://localhost:8000/api/v1/health`
- Readiness: `curl -i http://localhost:8000/api/v1/health/ready` (200 when PostgreSQL, pgvector and
  Redis are healthy, otherwise 503 with per-component detail)

The browser never calls the API directly. It calls the same-origin `/api/v1/*` route in Next.js,
which forwards to `API_INTERNAL_URL` with an explicit header allowlist.

### Fully containerised

```bash
docker compose --profile app up -d --build   # postgres, redis, api (runs migrations), web
```

## 5. Checks

```bash
pnpm lint && pnpm typecheck && pnpm test && pnpm build
```

API integration tests need running infrastructure:

```bash
cd apps/api
RUN_INTEGRATION_TESTS=1 uv run pytest -m integration
```

`scripts/verify.sh` runs everything in sequence and reports each result.

## Troubleshooting

| Symptom                                                          | Fix                                                                       |
| ---------------------------------------------------------------- | ------------------------------------------------------------------------- |
| Platform status shows **Unreachable**                            | The API is not running, or `API_INTERNAL_URL` is wrong                    |
| `pgvector` failing: _Extension not installed_                    | Run `pnpm db:migrate`                                                     |
| `failed to connect to the docker API … dockerDesktopLinuxEngine` | Start Docker Desktop and wait for the engine to start                     |
| API exits with `DATABASE_URL … Field required`                   | Create `.env` from `.env.example`                                         |
| Vitest `Failed to start forks worker` (undici)                   | Your jsdom needs a newer Node; keep jsdom 29.x or upgrade Node to ≥ 22.22 |
