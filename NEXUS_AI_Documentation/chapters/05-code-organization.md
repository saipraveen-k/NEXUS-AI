# Application Architecture and Code Organization

This chapter is a guided tour of the repository as it exists in the local workspace on 2026-12-09. It is written for the engineer who will maintain the platform: where things are, what each part is responsible for, how the parts depend on each other, and which boundaries must not be crossed. The complete file-level tree is in Appendix A.

## The repository at a glance

The repository is a **pnpm workspace** orchestrated by **Turborepo**. `pnpm-workspace.yaml` declares three package globs — `apps/*`, `packages/*` and `services/*` — and `turbo.json` defines the `build`, `lint`, `typecheck`, `test` and `dev` pipelines. The Python API is a workspace member too: `apps/api/package.json` wraps `uv` commands so that `pnpm test` and `pnpm lint` run both languages.

Table: Top-level folders

| Folder | Contents | Notes |
| --- | --- | --- |
| `apps/api` | FastAPI API, background worker, Alembic migrations, pytest suite | Python 3.12–3.13, managed with `uv` (`uv.lock`) |
| `apps/web` | Next.js 16 web application and Vitest suite | TypeScript 6, React 19, Tailwind CSS 4 |
| `packages/shared-types` | Zod schemas for every API response, with tests | Consumed by `apps/web` |
| `packages/agent-contracts` | README only | Placeholder; contracts live in `apps/api/app/schemas` |
| `services/agent-runtime`, `services/workers` | README only | Placeholders; the runtime and worker live in `apps/api` |
| `docs/` | Architecture, flows, data model, roadmap, API reference, security, setup, operations | Maintained alongside the code; corrected on 2026-12-08 (Chapter 40) |
| `database/` | Database conventions and the roles diagram | `database/init/` is empty |
| `infrastructure/` | Hosting notes | No deployment code (Chapter 34) |
| `scripts/` | `backup.sh`, `restore.sh`, `backup-drill.sh`, `verify.sh`, `lib/pg.sh` | Operations and the full local check |
| `.github/workflows/ci.yml` | Continuous integration | Format, lint, typecheck, tests, build, migrations, integration tests |

The tree below is generated from the local folder (generated directories such as `node_modules`, caches and build output are omitted; folders deeper than three levels are summarised with a file count):

```text
NEXUS AI/
├── .github/
│   └── workflows/
│       └── ci.yml
├── apps/
│   ├── api/
│   │   ├── app/  (143 files)
│   │   ├── migrations/  (22 files)
│   │   ├── tests/  (49 files)
│   │   ├── .dockerignore
│   │   ├── .python-version
│   │   ├── Dockerfile
│   │   ├── README.md
│   │   ├── alembic.ini
│   │   ├── package.json
│   │   ├── pyproject.toml
│   │   └── uv.lock
│   └── web/
│       ├── public/  (0 files)
│       ├── src/  (194 files)
│       ├── Dockerfile
│       ├── eslint.config.mjs
│       ├── next-env.d.ts
│       ├── next.config.ts
│       ├── package.json
│       ├── postcss.config.mjs
│       ├── tsconfig.json
│       └── vitest.config.ts
├── database/
│   ├── init/
│   └── README.md
├── docs/
│   ├── api/
│   │   └── README.md
│   ├── architecture/
│   │   ├── data-model.md
│   │   ├── flows.md
│   │   ├── overview.md
│   │   └── roadmap.md
│   ├── development/
│   │   └── setup.md
│   ├── operations/
│   │   └── backup-and-restore.md
│   ├── security/
│   │   └── README.md
│   └── README.md
├── infrastructure/
│   └── README.md
├── packages/
│   ├── agent-contracts/
│   │   └── README.md
│   └── shared-types/
│       ├── src/  (29 files)
│       ├── package.json
│       └── tsconfig.json
├── scripts/
│   ├── lib/
│   │   └── pg.sh
│   ├── backup-drill.sh
│   ├── backup.sh
│   ├── restore.sh
│   └── verify.sh
├── services/
│   ├── agent-runtime/
│   │   └── README.md
│   └── workers/
│       └── README.md
├── .dockerignore
├── .editorconfig
├── .env.example
├── .gitattributes
├── .gitignore
├── .prettierignore
├── .prettierrc.json
├── CHECKLIST.md
├── README.md
├── docker-compose.yml
├── package.json
├── pnpm-lock.yaml
├── pnpm-workspace.yaml
└── turbo.json
```

## Backend organization (`apps/api/app`)

The API package has 143 source files in eleven sub-packages plus three entry points.

Table: API entry points

| File | Role |
| --- | --- |
| `main.py` | Builds the FastAPI application: middleware stack, routers, exception handlers, health routes |
| `worker.py` | The background worker loop: lease reaping, workflow tick, task claims (Chapter 35) |
| `cli.py` | Operator commands, e.g. `set-plan` (Chapter 21) and `rotate-credentials` (Chapter 23) |

Table: API sub-packages and file counts

| Package | Files | Responsibility |
| --- | --- | --- |
| `api/` | 24 | `deps.py` (authentication, organization membership, two-factor policy, `require_role`, tenant session) and one route module per area under `api/v1/routes/` |
| `core/` | 15 | Configuration (`config.py`, pydantic-settings), security (`security.py`, `totp.py`, `crypto.py`, `cookies.py`), middleware, rate limiting, errors, money and exchange rates, plans, mailer |
| `db/` | 4 | Engine, declarative base with deterministic constraint names, `tenant_session` and `system_session` |
| `models/` | 16 | SQLAlchemy 2 models for all 39 tables |
| `schemas/` | 21 | Pydantic v2 request and response models, including `AgentConfig` validation and workflow step schemas |
| `services/` | 26 | Business logic: auth, organizations, team, tasks, approvals, audit, CRM, knowledge (with `pdf_text.py`, `docx_text.py`), finance, imports, marketing, operations, executive, insights, plans, industry packs, integrations, sync schedules, health |
| `agents/` | 4 | Agent registry service, the ten templates, the four industry packs |
| `runtime/` | 6 | `executor.py` (task to run), `engine.py` (the agent loop and delegation), `recorder.py` (run events, tool calls, approvals), `workflows.py`, `inbound.py` |
| `tools/` | 12 | `registry.py` (`ToolSpec`, `ToolContext`), `builtin.py` (the `TOOLS` registry), handlers per area (`business.py`, `finance.py`, `marketing.py`, `operations.py`, `executive.py`, `google.py`, `microsoft.py`, `slack.py`) and `policy.py` |
| `ai/` | 7 | Provider-neutral interface, router, catalog, Anthropic and Gemini providers, system prompt builder |
| `integrations/` | 4 | OAuth provider definitions and flow, webhook signing and SSRF guard, connector catalog |

### Dependency direction

The backend's internal dependencies point one way:

```text
api/v1/routes ──► api/deps ──► services ──► models, core
runtime ──► tools/policy ──► tools/* ──► services, integrations
runtime ──► ai (provider router) ──► Anthropic / Gemini HTTP
worker ──► runtime, services (schedules, syncs)
```

> **Analysis.** Two boundaries carry the platform's guarantees and should be preserved in any refactor. First, **only the runtime calls tool handlers, and only after `evaluate_tool_call`**; no route or service calls a Level 1 or Level 2 handler directly except `services/approvals.py`, which executes an approved payload. Second, **only `db/session.py` decides whether a session is tenant-scoped or system-scoped**; every new use of `system_session` widens the set of code that bypasses row-level security and should be reviewed as a security change (the current list is control S-14 in Appendix H).

## Frontend organization (`apps/web/src`)

Table: Web source folders

| Folder | Files | Responsibility |
| --- | --- | --- |
| `app/` | 40 | App Router route groups `(auth)`, `(account)`, `(onboarding)`, `(app)`; layouts; the `/api/v1/[...path]` proxy route |
| `components/` | 126 | Feature components in 19 folders (agents, approvals, auth, crm, dashboard, executive, finance, insights, integrations, knowledge, marketing, modules, onboarding, operations, providers, shell, tasks, ui, workflows) |
| `hooks/` | 15 | TanStack Query hooks per API area |
| `lib/` | 9 | API client, error handling, formatting helpers |
| `config/` | 2 | `navigation.ts` (sections, modules, phases, required capabilities) |
| `proxy.ts` | 1 | Next.js request proxy: redirects signed-out visitors, refreshes expired access tokens |
| `test/` | 1 | Vitest setup |

Each feature folder under `components/` follows the same pattern: a page-level view component (`*-view.tsx`), smaller cards and forms, and a co-located `*.test.tsx`. The `ui/` folder holds shared primitives (buttons, cards, dialogs, badges, tables) styled with Tailwind CSS 4. The `shell/` folder holds the application frame: sidebar navigation, organization switcher, brand mark and theme handling.

## Shared packages

`packages/shared-types` is the contract between the API and the web app. It contains one Zod schema module per API area (`agents.ts`, `auth.ts`, `crm.ts`, `executive.ts`, `finance.ts`, `governance.ts`, `health.ts`, `industry.ts`, `knowledge.ts`, `marketing.ts`, `operations.ts`, `organizations.ts`, `plans.ts`, `tasks.ts`, `team.ts`, `workflows.ts`) and 11 test files with 43 tests. The Python side defines the same shapes as Pydantic models; the two are kept in step by tests on both sides rather than by code generation.

> **Analysis.** Hand-maintained parallel schemas are a known source of drift. The project mitigates it by validating every response at runtime in the browser, so drift shows up as a visible error rather than wrong data. Generating the Zod schemas from FastAPI's OpenAPI document would remove the duplication; it is listed as a technical-debt item in Chapter 40.

## Infrastructure organization

Infrastructure is deliberately small:

- `docker-compose.yml` defines `postgres` (`pgvector/pgvector:pg17`), `redis`, `mailpit`, and — under the `app` profile — `api`, `worker` and `web`, built from `apps/api/Dockerfile` and `apps/web/Dockerfile`.
- `scripts/` holds the backup, restore and restore-drill scripts (Chapter 35) and `verify.sh`, which runs every check in order — format, lint, typecheck, unit tests, web build, infrastructure health, migrations and integration tests — and exits with the number of failures.
- `.github/workflows/ci.yml` runs equivalent checks in GitHub Actions. Its results on GitHub were not inspected for this book, because the documentation brief forbids reading remote repositories (feature F-93, *Implemented but not independently verified*).

## The module map

![The product's modules as the repository's own overview groups them: Platform (accounts, organizations, plans, audit, backups), AI (versioned agents, industry packs, tasks, approvals, workflows), Intelligence (CRM, knowledge, finance, marketing, operations, executive) and Integrations (Google Workspace, Microsoft 365, Slack, HubSpot, QuickBooks, webhooks). Source: `docs/architecture/overview.md`, rendered unchanged.](../diagrams/svg/repo-overview-modules.svg "Module map")

[[fig:repo-overview-modules]] maps directly onto the code: each Intelligence module has a service in `services/`, a route module in `api/v1/routes/`, a model file in `models/`, a component folder in `apps/web/src/components/` and a schema module in `packages/shared-types/src/`. The table below lists the correspondence.

Table: Module-to-code correspondence

| Module | Service | Routes | Models | Web components | Shared types |
| --- | --- | --- | --- | --- | --- |
| Tasks and runs | `services/tasks.py`, `runtime/` | `routes/tasks.py` | `models/task.py` | `components/tasks/` | `tasks.ts` |
| Agents | `agents/service.py` | `routes/agents.py` | `models/agent.py` | `components/agents/` | `agents.ts` |
| Approvals | `services/approvals.py` | `routes/approvals.py` | `models/governance.py` | `components/approvals/` | `governance.ts` |
| Workflows | `services/workflows.py`, `runtime/workflows.py` | `routes/workflows.py` | `models/workflow.py` | `components/workflows/` | `workflows.ts` |
| CRM | `services/crm.py` | `routes/crm.py` | `models/crm.py` | `components/crm/` | `crm.ts` |
| Knowledge | `services/knowledge.py` | `routes/knowledge.py` | `models/knowledge.py` | `components/knowledge/` | `knowledge.ts` |
| Finance | `services/finance.py`, `services/imports.py` | `routes/finance.py` | `models/finance.py` | `components/finance/` | `finance.ts` |
| Marketing | `services/marketing.py` | `routes/marketing.py` | `models/marketing.py` | `components/marketing/` | `marketing.ts` |
| Operations | `services/operations.py` | `routes/operations.py` | (reads other tables) | `components/operations/` | `operations.ts` |
| Executive | `services/executive.py` | `routes/executive.py` | `models/executive.py` | `components/executive/` | `executive.ts` |
| Integrations | `services/integrations.py`, `integrations/` | `routes/connections.py`, `routes/integrations.py` | `models/integration.py` | `components/integrations/` | — |

## Internal communication

There is no message bus. Components communicate through PostgreSQL:

- The API writes a `tasks` row with status `queued`; the worker claims it.
- The worker writes `agent_runs`, `tool_calls`, `run_events` and `approvals`; the API reads them for the Command Center timeline and the approvals inbox.
- Workflows advance by the worker reading and locking `workflow_runs` rows and creating step tasks.
- Redis is used only for rate-limit counters.

> **Analysis.** Using the database as the queue is a deliberate simplification. It gives transactional enqueueing (a task and its audit entry commit together), exact visibility for the UI and no extra infrastructure. Its limits — polling latency of about one second and database load from claims — are comfortable at the scale of a small-business platform and are discussed in Chapter 35.

## Architectural boundaries summarised

Table: Boundaries and what enforces them

| Boundary | Enforced by | Evidence |
| --- | --- | --- |
| Browser ↔ secrets | Same-origin proxy; no `NEXT_PUBLIC_` variables | `apps/web/src/app/api/v1/[...path]/route.ts` |
| Person ↔ organization | Membership check (404), `require_role`, two-factor policy | `apps/api/app/api/deps.py` |
| Organization ↔ organization | `SET LOCAL ROLE nexus_app` + RLS | `apps/api/app/db/session.py`; 16 tenancy tests |
| Agent ↔ tools | Allowlist + action level, evaluated in code | `apps/api/app/tools/policy.py` |
| Agent ↔ outside world | Approval gateway with payload hash | `apps/api/app/services/approvals.py` |
| Untrusted text ↔ instructions | Fenced data blocks; platform preamble | `ai/prompts.py`, `runtime/workflows.py`, `runtime/inbound.py` |
| API ↔ provider errors | Mapped, safe messages | `ai/anthropic_provider.py`, `ai/openai_compat_provider.py` |
