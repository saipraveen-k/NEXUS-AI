# NEXUS AI

**The Autonomous Business Operating System.**
_One business. One intelligence layer. A team of AI agents working together._

NEXUS AI is a multi-tenant SaaS platform where businesses run operations, sales, marketing,
finance and knowledge through coordinated AI agents, with human approval for every consequential
action.

> **Status: Phase 1 · Task 001 (foundation).** The monorepo, design system, application shell,
> API foundation, health checks and local infrastructure exist. Authentication, organizations,
> agents and every business module are **not implemented yet**. The UI says so instead of
> showing sample data. See [the roadmap](docs/architecture/roadmap.md).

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
pnpm db:migrate                   # enables the vector and pgcrypto extensions
pnpm dev                          # web on :3000, API on :8000
```

Open http://localhost:3000. The **Platform status** card on the Overview page reads
`GET /api/v1/health/ready` live and shows the state of each dependency.

Full instructions: [docs/development/setup.md](docs/development/setup.md).

## Common commands

| Command             | What it does                                          |
| ------------------- | ----------------------------------------------------- |
| `pnpm dev`          | Run web and API in watch mode (Turbo)                 |
| `pnpm lint`         | ESLint (web), `tsc` (shared-types), Ruff (API)        |
| `pnpm typecheck`    | TypeScript and mypy (strict)                          |
| `pnpm test`         | Vitest (web, shared-types) and pytest (API)           |
| `pnpm build`        | Production build of the web app                       |
| `pnpm format`       | Prettier (TS, CSS, Markdown, YAML)                    |
| `pnpm infra:up`     | Start PostgreSQL and Redis containers                 |
| `pnpm db:migrate`   | Apply Alembic migrations                              |
| `scripts/verify.sh` | Run every check, including live health against Docker |

## Principles

- **Honest by default.** No mock data stands in for real operations, and no feature claims to work before it does.
- **Tenant isolation in the backend.** Organization scoping and PostgreSQL RLS, never frontend filtering.
- **Human approval for consequential actions.** External or sensitive actions (Level 2) always need an approval bound to a payload hash.
- **Auditable agents.** Every important agent action is recorded.

See [docs/security/README.md](docs/security/README.md) and [docs/architecture/overview.md](docs/architecture/overview.md).
