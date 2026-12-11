# Development setup

## Prerequisites

| Tool           | Version | Notes                                                                         |
| -------------- | ------- | ----------------------------------------------------------------------------- |
| Node.js        | ≥ 22    | jsdom is pinned to 29.x so tests run on Node 22.14; newer jsdom needs ≥ 22.22 |
| pnpm           | 12.x    | `npm i -g pnpm` (or Corepack, if it can write to your Node directory)         |
| Python         | 3.12    | `uv python install 3.12`                                                      |
| uv             | ≥ 0.9   | Python package and environment manager                                        |
| Docker Desktop | recent  | Runs PostgreSQL 17 + pgvector, Redis 8 and Mailpit                            |

## 1. Configure the environment

```bash
cp .env.example .env
```

`.env` is git-ignored. The defaults work for local development. **Never** put production secrets in
`.env.example`. The API reads the repo-root `.env`; an optional `apps/api/.env` overrides it.

| Variable                                                                                   | Used by     | Purpose                                                                                                                             |
| ------------------------------------------------------------------------------------------ | ----------- | ----------------------------------------------------------------------------------------------------------------------------------- |
| `DATABASE_URL`                                                                             | API         | PostgreSQL URL (`postgresql+psycopg://…`). **Required.**                                                                            |
| `REDIS_URL`                                                                                | API         | Redis URL. **Required.**                                                                                                            |
| `CORS_ALLOWED_ORIGINS`                                                                     | API         | Comma-separated browser origins                                                                                                     |
| `HEALTH_CHECK_TIMEOUT_SECONDS`                                                             | API         | Per-dependency timeout for readiness checks                                                                                         |
| `LOG_LEVEL`, `LOG_JSON`                                                                    | API         | Structured logging                                                                                                                  |
| `JWT_SECRET`                                                                               | API         | Signs access tokens (≥ 32 chars). **Required.** Dev placeholders are rejected in staging/production                                 |
| `ACCESS_TOKEN_TTL_SECONDS`, `REFRESH_TOKEN_TTL_SECONDS`                                    | API         | Session lifetimes (default 15 min / 30 days)                                                                                        |
| `ALLOW_REGISTRATION`                                                                       | API         | `false` disables self-service sign-up                                                                                               |
| `LOGIN_RATE_LIMIT_*`                                                                       | API         | Sign-in attempts per email per window (IP limit is 3×)                                                                              |
| `GEMINI_API_KEY`, `GEMINI_BASE_URL`                                                        | API         | Google Gemini credential (free tier available; server-side only). Free-tier data may be used by Google: demo data only              |
| `ANTHROPIC_API_KEY`                                                                        | API         | Claude credential (server-side only). Needed for `web.search`/`web.fetch`. Without any AI key, agents can be configured but not run |
| `NAIE_ENABLED`, `GEMINI_BILLING_TIER`                                                      | API, Worker | [Adaptive model routing](../operations/naie.md) on or off; whether the Gemini key is `free` or `paid`                               |
| `AGENT_TEST_RUNS_PER_HOUR`, `AI_REQUEST_TIMEOUT_SECONDS`                                   | API         | Test-run limit per organization; model request timeout                                                                              |
| `COOKIE_SECURE`                                                                            | API         | Override the `Secure` cookie flag (default: on outside development/test)                                                            |
| `TASKS_PER_HOUR`, `WORKER_CONCURRENCY`, `TASK_LEASE_SECONDS`                               | Worker      | Task rate limit per organization; tasks per worker process; lease length before a lost task is failed                               |
| `INBOUND_POLL_INTERVAL_SECONDS`                                                            | Worker      | How often email and Slack triggers are polled                                                                                       |
| `JWT_PREVIOUS_SECRETS`                                                                     | API         | Old signing keys still accepted during a rotation                                                                                   |
| `API_RATE_LIMIT_PER_MINUTE`                                                                | API         | API-wide rate limit per client                                                                                                      |
| `REQUIRE_EMAIL_VERIFICATION`, `EMAIL_VERIFICATION_TTL_HOURS`, `PASSWORD_RESET_TTL_MINUTES` | API         | Email verification and password reset                                                                                               |
| `SMTP_*`, `EMAIL_FROM`                                                                     | API         | Outgoing email. Without `SMTP_HOST`, emails are logged in development                                                               |
| `CREDENTIALS_ENCRYPTION_KEY`                                                               | API         | Fernet key for OAuth tokens, webhook secrets and two-factor secrets. The example key is refused outside development                 |
| `ALLOW_PRIVATE_WEBHOOK_TARGETS`                                                            | API         | Allows webhooks to private addresses (development only)                                                                             |
| `GOOGLE_OAUTH_*`, `MICROSOFT_OAUTH_*`, `SLACK_*`, `HUBSPOT_*`, `QUICKBOOKS_*`              | API         | OAuth apps for each integration. Leave empty and the Connected Apps page shows how to configure it                                  |
| `PUBLIC_WEB_URL`, `PUBLIC_API_URL`                                                         | API         | Links in emails and OAuth redirect URIs                                                                                             |
| `API_INTERNAL_URL`                                                                         | Web         | Server-side address of the API for the `/api/v1/*` proxy (default `http://127.0.0.1:8000`)                                          |
| `POSTGRES_*`, `*_PORT`                                                                     | Compose     | Container credentials and host ports (bound to 127.0.0.1)                                                                           |

> **Use `127.0.0.1`, not `localhost`, in URLs.** On Windows, `localhost` can resolve to IPv6 `::1`
> first. The containers listen on IPv4 loopback only, and psycopg would wait on the dead IPv6 address.
> PostgreSQL is published on **5433** so it doesn't collide with a natively installed PostgreSQL.

## 2. Install dependencies

```bash
pnpm install
cd apps/api && uv sync && cd ../..
```

## 3. Start infrastructure

```bash
pnpm infra:up          # docker compose up -d postgres redis mailpit
docker compose ps      # both should report (healthy)
pnpm db:migrate        # alembic upgrade head: all tables and RLS policies (0001–0022)
```

**Local email.** `pnpm infra:up` also starts [Mailpit](https://mailpit.axllent.org/), which catches
every email the app sends. Set `SMTP_HOST=127.0.0.1`, `SMTP_PORT=1025`, `SMTP_SECURITY=none` and
`EMAIL_FROM` in `.env`, then read verification, reset and security emails at
http://localhost:8025. Nothing reaches real inboxes.

## 4. Run the apps

```bash
pnpm dev                              # both, via Turbo
pnpm --filter @nexus/web dev          # web only  → http://localhost:3000
pnpm --filter @nexus/api dev          # API only  → http://localhost:8000
pnpm worker                           # task worker (runs agent tasks; needs GEMINI_API_KEY or ANTHROPIC_API_KEY)
```

- API docs (non-production only): http://localhost:8000/api/docs
- Liveness: `curl http://localhost:8000/api/v1/health`
- Readiness: `curl -i http://localhost:8000/api/v1/health/ready` (200 when PostgreSQL, pgvector and
  Redis are healthy, otherwise 503 with per-component detail)

```mermaid
flowchart LR
    browser["Browser<br/>localhost:3000"] --> web["Next.js dev server"]
    web -->|"/api/v1/* proxy"| api["FastAPI<br/>127.0.0.1:8000"]
    api --> pg[("PostgreSQL<br/>127.0.0.1:5433")]
    api --> redis[("Redis<br/>127.0.0.1:6379")]
    worker["pnpm worker"] --> pg
    worker --> redis
```

The browser never calls the API directly. It calls the same-origin `/api/v1/*` route in Next.js,
which forwards to `API_INTERNAL_URL` with explicit header and cookie allowlists.

### First run

1. Open http://localhost:3000. You'll be redirected to **Sign in**.
2. Choose **Create an account**. Passwords need at least 12 characters.
3. Create your organization. You become its owner and land on the Overview.

Sessions use httpOnly cookies: a 15-minute access token, refreshed silently by `src/proxy.ts`
(page loads) or the API client (in-page requests), inside a 30-day session.

**Windows note:** the API's dev script runs uvicorn with
`--loop app.core.eventloop:new_selector_loop`, because psycopg's async driver cannot run on
Windows' default Proactor event loop.

### Fully containerised

```bash
docker compose --profile app up -d --build   # postgres, redis, api (runs migrations), web
```

## 5. Checks

```bash
pnpm lint && pnpm typecheck && pnpm test && pnpm build
```

API integration tests need running infrastructure. They create (and drop) a separate
`nexus_test` database on the same server, run all migrations into it, and use Redis DB 15. Your
development data is never touched.

```bash
cd apps/api
RUN_INTEGRATION_TESTS=1 uv run pytest -m integration
```

Tests that call real models cost money and are skipped unless you set `RUN_LIVE_AI_TESTS=1` (see
[NAIE](../operations/naie.md)).

`scripts/verify.sh` runs everything in sequence and reports each result.

## Troubleshooting

| Symptom                                                               | Fix                                                                                    |
| --------------------------------------------------------------------- | -------------------------------------------------------------------------------------- |
| Platform status shows **Unreachable**                                 | The API is not running, or `API_INTERNAL_URL` is wrong                                 |
| `pgvector` failing: _Extension not installed_                         | Run `pnpm db:migrate`                                                                  |
| `failed to connect to the docker API … dockerDesktopLinuxEngine`      | Start Docker Desktop and wait for the engine to start                                  |
| API exits with `DATABASE_URL … Field required`                        | Create `.env` from `.env.example`                                                      |
| Vitest `Failed to start forks worker` (undici)                        | Your jsdom needs a newer Node; keep jsdom 29.x or upgrade Node to ≥ 22.22              |
| `ports are not available … 5432`                                      | A native PostgreSQL owns 5432; keep `POSTGRES_PORT=5433`                               |
| Alembic or the API hang on start                                      | `localhost` is resolving to IPv6; use `127.0.0.1` in `DATABASE_URL`/`REDIS_URL`        |
| `InterfaceError: Psycopg cannot use the 'ProactorEventLoop'`          | Start uvicorn with `--loop app.core.eventloop:new_selector_loop` (the dev script does) |
| Docker Desktop crashes: _Inference manager … remove …dockerInference_ | Quit Docker Desktop, rename `%LOCALAPPDATA%\Docker                                     |
| un`to`run.old`, start Docker again                                    |
| Sign-in returns 503 _temporarily unavailable_                         | Redis is down. Authentication fails closed without rate limiting                       |
| Writes return 403 `origin_rejected`                                   | Add your web origin to `CORS_ALLOWED_ORIGINS`                                          |
