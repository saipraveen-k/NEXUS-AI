# NEXUS AI

**The Autonomous Business Operating System.**
_One business. One intelligence layer. A team of AI agents working together._

NEXUS AI is a multi-tenant SaaS platform where businesses run operations, sales, marketing,
finance and knowledge through coordinated AI agents, with human approval for every consequential
action.

> **Status: Phase 1 · Task 004 complete.** Foundation, authentication, organizations, RBAC,
> row-level-security tenant isolation and an audit log (Tasks 001–002); the agent platform
> foundation: Claude provider, tool framework with action levels, versioned agents (Task 003);
> and the agent runtime: a background worker that executes tasks with policy-checked tools and
> Supervisor delegation, recorded as a live timeline in the AI Command Center (Task 004).
> The approval gateway and the business modules are **not implemented yet**. See
> [the roadmap](docs/architecture/roadmap.md).

## Repository layout

```
apps/
  web/                 Next.js 16 (App Router) frontend: design system, app shell, dashboard
  api/                 FastAPI modular monolith: /api/v1, health checks, Alembic migrations
services/
  agent-runtime/       (planned) LangGraph agent orchestration
  workers/             (planned) background jobs: document processing, workflows
packages/
  shared-types/        Zod schemas mirroring API contracts, shared by TS apps
  agent-contracts/     (planned) agent input/output schemas
infrastructure/        Docker and deployment notes
database/              Database conventions (migrations live in apps/api/migrations)
docs/                  architecture · development · security · api
scripts/               Developer scripts
```

## Quick start

Prerequisites: **Node.js ≥ 22**, **pnpm 12**, **Python 3.12** with **[uv](https://docs.astral.sh/uv/)**, **Docker Desktop**.

```bash
cp .env.example .env              # local development defaults
pnpm install                      # JS workspace
(cd apps/api && uv sync)          # Python API
pnpm infra:up                     # PostgreSQL (pgvector) + Redis
pnpm db:migrate                   # extensions, identity tables, RLS policies
pnpm dev                          # web on :3000, API on :8000
pnpm worker                       # task worker (needs ANTHROPIC_API_KEY to run agents)
```

Open http://localhost:3000, create an account, then create your organization. The
**Platform status** card on the Overview reads `GET /api/v1/health/ready` live.

Full instructions: [docs/development/setup.md](docs/development/setup.md).

## Common commands

| Command             | What it does                                           |
| ------------------- | ------------------------------------------------------ |
| `pnpm dev`          | Run web and API in watch mode (Turbo)                  |
| `pnpm lint`         | ESLint (web), `tsc` (shared-types), Ruff (API)         |
| `pnpm typecheck`    | TypeScript and mypy (strict)                           |
| `pnpm test`         | Vitest (web, shared-types) and pytest unit tests (API) |
| `pnpm build`        | Production build of the web app                        |
| `pnpm format`       | Prettier (TS, CSS, Markdown, YAML)                     |
| `pnpm infra:up`     | Start PostgreSQL and Redis containers                  |
| `pnpm db:migrate`   | Apply Alembic migrations                               |
| `scripts/verify.sh` | Run every check, including live health against Docker  |

## Principles

- **Honest by default.** No mock data stands in for real operations, and no feature claims to work before it does.
- **Tenant isolation in the backend.** API membership checks, RBAC and PostgreSQL RLS, never frontend filtering. Cross-tenant access is covered by API- and SQL-level tests.
- **Human approval for consequential actions.** External or sensitive actions (Level 2) always need an approval bound to a payload hash.
- **Auditable agents.** Every important agent action is recorded.

See [docs/security/README.md](docs/security/README.md) and [docs/architecture/overview.md](docs/architecture/overview.md).
