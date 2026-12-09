# Technology Stack

This chapter lists the technologies NEXUS AI is built with, the versions declared in the repository, and the reasons for the main choices. Versions are the **minimum versions declared** in `apps/api/pyproject.toml`, `apps/web/package.json`, the root `package.json` and `docker-compose.yml` as of 2026-12-08; the exact installed versions are pinned in the lock files (`uv.lock`, `pnpm-lock.yaml`).

## Overview

Table: The stack by layer

| Layer | Technology | Declared version | Role |
| --- | --- | --- | --- |
| Web app | Next.js (App Router) | ^16.4.6 | Pages, layouts, server-side proxy to the API |
| | React | ^19.3.1 | User interface |
| | TypeScript | ~6.0.3 | Type safety across the web app and shared types |
| | Tailwind CSS | ^4.3.5 | Styling and design tokens |
| | Radix UI, cmdk, lucide-react, motion | ^1.8.1, ^1.1.1, ^1.85.0, ^14.14.0 | Accessible primitives, command palette, icons, animation |
| | TanStack Query | ^5.108.4 | Server state, caching and polling |
| | React Hook Form + Zod | ^7.92.0, ^4.6.7 | Forms and client-side validation |
| | Vitest + Testing Library | ^5.1.2, ^16.3.3 | Component tests |
| API and worker | Python | ≥ 3.12, < 3.14 | Language |
| | FastAPI + Uvicorn | ≥ 0.165.0, ≥ 0.55.0 | HTTP API, OpenAPI schema |
| | Pydantic + pydantic-settings | ≥ 2.14.4, ≥ 2.16.3 | Validation, settings, tool input models |
| | SQLAlchemy (async) + psycopg 3 | ≥ 2.1.9, ≥ 3.3.9 | ORM and PostgreSQL driver |
| | Alembic | ≥ 1.20.1 | Migrations |
| | redis-py | ≥ 8.2.0 | Rate limits |
| | structlog | ≥ 26.1.0 | Structured logs |
| | argon2-cffi, PyJWT, cryptography | ≥ 25.1.0, ≥ 2.15.1, ≥ 51.0.0 | Passwords, tokens, credential encryption |
| | anthropic SDK | ≥ 2.16.0 | Claude models |
| | httpx2 | ≥ 2.17.0 | HTTP client (Gemini, integrations, webhooks) |
| | pypdf | ≥ 7.2.0 | PDF text extraction |
| | pytest, ruff, mypy | ≥ 9.2.0, ≥ 0.17.6, ≥ 2.4.1 | Tests, lint and format, type checking |
| Data | PostgreSQL with pgvector | image `pgvector/pgvector:pg17` (17.12 observed) | System of record, RLS, full-text search |
| | Redis | image `redis:8-alpine` | Rate-limit counters |
| Local email | Mailpit | image `axllent/mailpit:v1` | Captures email in development |
| AI | Anthropic Claude; Google Gemini (OpenAI-compatible endpoint) | — | Model providers (Chapter 9) |
| Tooling | pnpm, Turborepo, Node.js | pnpm 12.25.1, Node ≥ 22 | Monorepo build and scripts |

## Repository structure and tooling

The repository is a **pnpm workspace** orchestrated by **Turborepo** (`turbo.json`): `apps/web` (Next.js), `apps/api` (FastAPI and the worker, managed with **uv**), and `packages/shared-types` (TypeScript types shared with the web app). Three further folders — `packages/agent-contracts`, `services/agent-runtime` and `services/workers` — contain only README files that point to where the corresponding code actually lives (in `apps/api`); they are placeholders from the original plan (Chapter 5). Continuous integration is defined in `.github/workflows/ci.yml`: lint, type checks, tests and build for both apps, with API integration tests against PostgreSQL and Redis service containers.

## Why these choices

**PostgreSQL as the centre.** One database provides relational integrity, row-level security for tenancy, full-text search for knowledge, JSONB for flexible run data, advisory locks for limit checks and `SKIP LOCKED` queues for the worker — removing the need for a separate search engine, queue or document store. pgvector is present for future semantic search. This keeps the operational footprint small, which suits small-business deployments.

**A queue in the database, not a broker.** The worker claims tasks with `FOR UPDATE SKIP LOCKED` (Chapter 10). For the expected volumes — tens to thousands of tasks a day per installation — PostgreSQL is a reliable queue, and keeping tasks, runs and approvals in one transactional store makes atomic operations (such as creating a workflow step task and updating its run) simple. Redis is used only for rate-limit counters.

**FastAPI and Pydantic.** Type-annotated request and response models generate the OpenAPI schema and validate inputs; the same Pydantic models define **tool inputs**, so a tool's JSON Schema sent to the model and the validation applied when it runs come from one source.

**Async Python.** Agent runs spend most of their time waiting for model and integration calls; `asyncio` lets one worker process hold several runs (`WORKER_CONCURRENCY`) cheaply.

**Anthropic Messages as the internal format.** The platform speaks Anthropic's content-block format internally; the Gemini provider translates to and from Google's OpenAI-compatible Chat Completions endpoint, including tool-schema reduction and preserving Gemini's "thought signatures" on tool calls (`ai/openai_compat_provider.py`). Adding another provider means writing one adapter, not changing the engine.

**Next.js with a server-side proxy.** The browser talks only to the Next.js app, which forwards `/api/v1` requests to the API with the session cookies. No secrets or API addresses are exposed to the browser (no `NEXT_PUBLIC_` variables).

**argon2id, short JWTs, rotating refresh tokens, MultiFernet.** Current recommendations for password storage and session management [E119][E120], with key rotation built in.

## What is deliberately absent

- **No agent framework** (LangChain, LangGraph, CrewAI). The engine, executor, recorder and policy engine together are about 1,100 lines of the project's own code (`runtime/engine.py`, `executor.py`, `recorder.py`, `tools/policy.py`); this keeps the policy engine, approval gateway and recorder in full control of every step.
- **No vector database, message broker or search service** — PostgreSQL covers these needs at current scale.
- **No ORM-level multi-tenancy plugin** — tenancy is enforced by the database itself.
- **No infrastructure-as-code** and no deployed environment (Chapter 34).

## Status

Table: Stack verification

| Aspect | Status |
| --- | --- |
| Local stack runs (Docker Compose: PostgreSQL 17 + pgvector, Redis 8, Mailpit; API, worker, web) | Implemented and verified (2026-12-08) |
| CI pipeline definition | Implemented (definition present); CI runs not observed in this documentation project, which did not use GitHub |
| Dependency vulnerability audit | Not done |
