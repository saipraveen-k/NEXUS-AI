# NEXUS AI

**The Autonomous Business Operating System.**
_One business. One intelligence layer. A team of AI agents working together._

NEXUS AI is a multi-tenant SaaS platform where a business runs sales, marketing, finance,
operations and knowledge with coordinated AI agents. People stay in control: every external or
sensitive action needs a human approval bound to the exact payload that was reviewed.

> **Status:** Phases 1–3 are done, Phase 4 integrations are done except WhatsApp and Xero, and
> Phase 5 has plans, enforced two-factor, admin tools, industry packs and backups. Integrations
> need your own OAuth apps, and agents need a Gemini or Anthropic API key. See
> [the roadmap](docs/architecture/roadmap.md) for what is done and what is planned.

```mermaid
flowchart LR
    person([Person]) --> web["Next.js web app"]
    web -->|"/api/v1"| api["FastAPI API"]
    api --> pg[("PostgreSQL<br/>row-level security")]
    api --> redis[("Redis")]
    worker["Worker"] --> pg
    worker --> ai["Gemini or Claude"]
    api --> gw{"Approval gateway"}
    gw -->|approved, payload hash matches| ext["Gmail, Outlook, Slack,<br/>calendars, webhooks"]
```

## What it does

| Area           | Highlights                                                                                                                 |
| -------------- | -------------------------------------------------------------------------------------------------------------------------- |
| Agents         | Versioned agents on Gemini or Claude, a Supervisor that delegates, industry packs, live run timeline in the Command Center |
| Model routing  | Chooses Gemini or Claude for each agent run by difficulty, policy, privacy and budget, with a fallback when one fails      |
| Governance     | Tool action levels, approval gateway with payload hashes, full audit log with CSV export                                   |
| Workflows      | Multi-step agent procedures started by hand, on a schedule, by webhook, or by new email or Slack messages                  |
| Intelligence   | CRM with referrals, knowledge base with citations, finance ledger and invoices, marketing, operations, executive view      |
| Integrations   | Google Workspace, Microsoft 365, Slack, HubSpot and QuickBooks imports (on demand or scheduled), signed webhooks           |
| Administration | Roles, invitations, two-factor (optionally required), signed-in devices, plans with usage limits, backups                  |

## Repository layout

```
apps/
  web/                 Next.js 16 (App Router) frontend and same-origin API proxy
  api/                 FastAPI modular monolith, agent runtime, worker, Alembic migrations
packages/
  shared-types/        Zod schemas for every API response, shared with the web app
  agent-contracts/     (placeholder)
services/              (placeholders: the runtime and worker live in apps/api)
infrastructure/        Hosting notes (Dockerfiles live in apps/api and apps/web)
database/              Database conventions and migration list
docs/                  Architecture, API, security, operations, development
scripts/               verify, backup, restore and restore-drill scripts
```

## Quick start

Prerequisites: **Node.js ≥ 22**, **pnpm 12**, **Python 3.12** with
**[uv](https://docs.astral.sh/uv/)** and **Docker Desktop**.

```bash
cp .env.example .env              # local development defaults
pnpm install                      # JS workspace
(cd apps/api && uv sync)          # Python API
pnpm infra:up                     # PostgreSQL, Redis and Mailpit (local email)
pnpm db:migrate                   # all tables and row-level security policies
pnpm dev                          # web on :3000, API on :8000
pnpm worker                       # runs agent tasks and workflows (needs GEMINI_API_KEY or ANTHROPIC_API_KEY)
```

Open http://localhost:3000, create an account, then create your organization. Full instructions:
[docs/development/setup.md](docs/development/setup.md).

## Common commands

| Command                                           | What it does                                            |
| ------------------------------------------------- | ------------------------------------------------------- |
| `pnpm dev`                                        | Run web and API in watch mode (Turbo)                   |
| `pnpm worker`                                     | Run the background worker                               |
| `pnpm lint`                                       | ESLint (web), `tsc` (shared-types), Ruff (API)          |
| `pnpm typecheck`                                  | TypeScript and mypy (strict)                            |
| `pnpm test`                                       | Vitest (web, shared-types) and pytest unit tests (API)  |
| `pnpm build`                                      | Production build of the web app                         |
| `pnpm format`                                     | Prettier (TS, CSS, Markdown, YAML)                      |
| `pnpm infra:up`                                   | Start PostgreSQL, Redis and Mailpit containers          |
| `pnpm db:migrate`                                 | Apply Alembic migrations                                |
| `scripts/verify.sh`                               | Run every check, including live health against Docker   |
| `scripts/backup.sh`, `scripts/backup-drill.sh`    | Back up the database; prove a backup restores correctly |
| `uv run python -m app.cli set-plan <slug> <plan>` | Change an organization's plan (from `apps/api`)         |

## Documentation

| Document                                                    | Contents                                                         |
| ----------------------------------------------------------- | ---------------------------------------------------------------- |
| [Architecture overview](docs/architecture/overview.md)      | Components, tenant isolation, AI layer, worker, deployment       |
| [Request and agent flows](docs/architecture/flows.md)       | Sequence diagrams: sign-in, tasks, approvals, workflows, imports |
| [Data model](docs/architecture/data-model.md)               | Entity-relationship diagrams for every table                     |
| [Adaptive model routing](docs/architecture/naie.md)         | How models are chosen, budgets, failover, status                 |
| [Roadmap](docs/architecture/roadmap.md)                     | Done and planned, by phase                                       |
| [API reference](docs/api/README.md)                         | Every endpoint, role and response                                |
| [Security](docs/security/README.md)                         | Controls and the tests that prove them                           |
| [Backup and restore](docs/operations/backup-and-restore.md) | Backups, restores and drills                                     |
| [Project checklist](CHECKLIST.md)                           | Verified checks, rules, features and production steps            |
| [Development setup](docs/development/setup.md)              | Install, configure, run, test, troubleshoot                      |

## Principles

- **Honest by default.** No mock data stands in for real operations, and no feature claims to
  work before it does. Missing figures show "—" with a reason.
- **Tenant isolation in the backend.** Membership checks, roles and PostgreSQL row-level
  security, never frontend filtering.
- **Human approval for consequential actions.** External or sensitive actions need an approval
  bound to a payload hash; a changed payload needs a new approval.
- **Exact numbers.** Money is calculated deterministically in integer minor units. AI explains
  figures but never invents them.
- **Auditable agents.** Every important agent action is recorded.
