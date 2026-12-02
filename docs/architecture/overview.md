# Architecture overview

## Shape: a modular monolith plus workers

NEXUS AI starts as a **modular monolith** (one FastAPI app with clear internal module boundaries)
plus **independently runnable background workers**. It does not start as a set of microservices.
Modules can be extracted later if scaling or ownership requires it.

```
Browser ──► Next.js (apps/web) ──/api/v1 proxy──► FastAPI (apps/api) ──► PostgreSQL 17 + pgvector
                                                       │                 └► Redis 8
                                                       ├─► agent runtime (services/agent-runtime, planned)
                                                       └─► workers (services/workers, planned)
```

| Boundary      | Location                 | Responsibility                                                           |
| ------------- | ------------------------ | ------------------------------------------------------------------------ |
| Frontend      | `apps/web`               | UI, design system, same-origin API proxy. No secrets, no business rules. |
| API           | `apps/api`               | Auth, tenancy, authorization, persistence, approval gateway              |
| Agent runtime | `services/agent-runtime` | LangGraph orchestration, model provider abstraction, tool execution      |
| Workers       | `services/workers`       | Document processing, embeddings, scheduled workflows                     |
| Contracts     | `packages/*`             | Shared, runtime-validated schemas                                        |

## API conventions (`apps/api`)

- All routes are versioned under **`/api/v1`**.
- **App factory** (`app/main.py: create_app`) takes explicit `Settings`, so tests build isolated apps.
- **Settings** (`app/core/config.py`) come from the environment. Connection URLs have no defaults,
  so a misconfigured deployment fails at startup.
- **Error envelope**: every error is `{"error": {code, message, request_id, details}}`.
  Unhandled exceptions are logged and return a generic 500; internals never reach clients.
- **Request IDs**: `X-Request-ID` is accepted when safe (`[A-Za-z0-9._-]{8,128}`), otherwise
  generated. It is echoed on responses and bound to every log line.
- **Structured logging**: structlog, with JSON output when `LOG_JSON=true`.
- **Health**: `/health` (liveness, no dependency I/O) and `/health/ready` (PostgreSQL, pgvector
  extension, Redis; each check has a timeout; failures report the exception _type_ only).
- **Persistence**: SQLAlchemy 2 async with psycopg 3, and Alembic migrations in `apps/api/migrations`.
  The naming convention in `app/db/base.py` keeps constraint names deterministic.

## Frontend conventions (`apps/web`)

- **Navigation registry** (`src/config/navigation.ts`) is the single source of truth for the
  sidebar, breadcrumbs, command palette and module pages. Each module declares its `availability`,
  delivery `phase`, `capabilities` and `requires`. A test checks that every entry has a real page.
- **Design tokens** live in `src/app/globals.css` as CSS variables (dark by default, `.light`
  override) mapped into Tailwind v4 via `@theme inline`. Components use semantic utilities only
  (`bg-surface`, `text-fg-muted`, `border-border`), never raw colours.
- **UI primitives** (`src/components/ui`) are shadcn-style wrappers over Radix (`radix-ui`), with
  `cva` variants.
- **Data fetching**: TanStack Query plus `apiRequest`, which validates every response with Zod
  schemas from `@nexus/shared-types`. Malformed payloads are rejected, never rendered.
- **Honest empty states**: KPI tiles take `value: number | null`; `null` renders "—" with an
  explanation. Planned modules render `ModulePage`, which describes the module and never shows
  sample data.

## Identity and tenancy (implemented in Task 002)

- **Entities:** `users`, `organizations`, `memberships` (role enum `owner|admin|member|viewer`),
  `auth_sessions`, `auth_refresh_tokens`, `audit_logs`. UUID primary keys
  (`gen_random_uuid()`), timestamps, deterministic constraint names.
- **Two session kinds** (`app/db/session.py`):
  - _Tenant sessions_ switch to the `nexus_app` role with `SET LOCAL ROLE` and set `app.user_id` /
    `app.org_id` on **every** transaction begin (SQLAlchemy `after_begin` hook). RLS policies
    decide visibility. All request handlers use these.
  - _System sessions_ bypass RLS and are used only by authentication.
- **Request pipeline** (`app/api/deps.py`): `get_principal` (JWT plus live session) →
  `get_org_context` (membership, 404 for non-members) → `require_role` → tenant session.
- **Writes and audit:** audit entries are added in the same transaction as the action they record.
- **Models avoid `RETURNING`:** every server-defaulted column also has a Python default.
  `RETURNING` is checked against SELECT policies, which may not yet see a row inserted in the same
  statement.
- **Future tenant tables** (agents, tasks, knowledge…) carry `organization_id` and a policy of the
  form `organization_id = app_current_org_id() AND organization_id IN (SELECT app_user_org_ids())`.

Database roles: migrations and the API connect as a non-superuser **owner** role (granted
`nexus_app`). The application never connects as a superuser or a `BYPASSRLS` role in production.

## AI layer (implemented in Task 003)

| Module                         | Responsibility                                                                                                                            |
| ------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------- |
| `app/ai/catalog.py`            | Allowlisted models with explicit capabilities (efforts, temperature support, refusal fallback, list prices)                               |
| `app/ai/provider.py`           | Provider-neutral `ModelProvider` protocol and result types                                                                                |
| `app/ai/anthropic_provider.py` | Claude through the official SDK: `output_config.effort`, server-side refusal fallbacks, typed error mapping, key check via the Models API |
| `app/ai/prompts.py`            | Platform preamble + organization instructions                                                                                             |
| `app/tools/`                   | Tool specs (Level 0/1/2, client or provider-executed), registry, policy engine                                                            |
| `app/agents/`                  | Templates for the 10 agents, registry service (versions, test runs, usage)                                                                |

Agents are stored as `agents` (identity and status) plus immutable `agent_versions` (instructions,
model, effort, tools, limits). Editing creates a new version, and runs record which version they
used. The model provider is created once per process and injected through `app.state`, so tests
substitute a recording fake.

## Agent runtime (implemented in Task 004)

```
POST /tasks ──► tasks (queued) ──► worker: claim (FOR UPDATE SKIP LOCKED, lease)
                                       │
                                       ▼
                         executor: load agent, delegates, conversation history
                                       │
                                       ▼
          engine.run_agent: model turn → tool calls → policy → execute / deny / needs approval
                │                       └─ delegate_to_agent → child run (depth 1)
                ▼
     recorder: agent_runs · tool_calls · run_events · usage_records  (tenant session as creator)
```

- **Worker** (`app/worker.py`, `python -m app.worker`): N concurrent tasks per process, any number
  of processes. Leases are renewed while running; expired leases are failed as `worker_lost`.
- **Engine** (`app/runtime/engine.py`): manual Messages-API loop. Assistant content is replayed
  unchanged (thinking, server-tool and fallback blocks included); `pause_turn` is resumed; refusals
  fail the run.
- **Timeline**: `run_events` is the human-readable record the Command Center shows live (polled
  every 1.5 s while a task is active).

## Web authentication flow

```
browser ──cookies──► Next.js ──► src/proxy.ts       no cookies → /sign-in; expired access → silent refresh
                            ├──► (app)/layout.tsx   GET /users/me (authoritative) → SessionProvider
                            └──► /api/v1/* proxy    forwards nexus_* cookies, Origin, X-Organization-ID
```

The active organization is a non-sensitive preference cookie (`nexus_org`). The API re-checks
membership on every request, so a tampered value only produces 404s.
