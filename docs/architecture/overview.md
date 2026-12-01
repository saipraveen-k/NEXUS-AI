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

## Data and tenancy (planned in upcoming Phase 1 tasks)

- UUID primary keys (`gen_random_uuid()` from pgcrypto, enabled in migration `0001`).
- Every tenant-owned table has `organization_id`, with PostgreSQL **Row-Level Security** policies
  keyed on a per-transaction setting (`SET LOCAL app.current_org_id`).
- The application connects as a **non-superuser role** so RLS is enforced. Superuser is used for
  migrations only.
- JSONB for agent configurations and execution payloads; pgvector for document embeddings.
