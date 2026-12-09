# Development and Testing

This chapter describes how a developer runs NEXUS AI locally, how the code is checked, and what the test suite does and does not prove. It is based on `docs/development/setup.md`, the CI definition and the test inventory generated for this book.

## Local development

![Running the apps locally: the browser opens the Next.js dev server on localhost:3000, which proxies `/api/v1/*` to FastAPI on 127.0.0.1:8000; the API and the worker (`pnpm worker`) use PostgreSQL on 127.0.0.1:5433 and Redis on 127.0.0.1:6379. Source: `docs/development/setup.md` (section 4), rendered unchanged.](../diagrams/svg/repo-setup-4-run-the-apps.svg "Running the apps locally")

Table: Local setup steps (`docs/development/setup.md`)

| Step | Command | Result |
| --- | --- | --- |
| 1. Configure | copy `.env.example` to `.env` and fill in values | Settings for API, worker and web (names in Appendix D) |
| 2. Install | `pnpm install` | Node and Python dependencies (the API uses uv) |
| 3. Infrastructure | `pnpm infra:up` | PostgreSQL (pgvector), Redis and Mailpit in Docker |
| | `pnpm db:migrate` | `alembic upgrade head`: all tables and RLS policies (0001–0020) |
| 4. Run | `pnpm dev` | Web on `localhost:3000`, API on `localhost:8000` |
| | `pnpm worker` | Task worker; needs `GEMINI_API_KEY` or `ANTHROPIC_API_KEY` |
| Alternative | `docker compose --profile app up -d --build` | Everything in containers; the API container runs migrations |
| 5. Check | `pnpm lint && pnpm typecheck && pnpm test && pnpm build` | All static checks, tests and builds |

Mailpit captures all email sent in development (verification and password-reset links), so no real email is sent while developing. `scripts/verify.sh` runs every check in sequence and reports each result.

> **Internal evidence.** The local stack was started and used for this book on 2026-12-08: all screenshots were captured from it, seven tasks were run against the Gemini API, and the demo workflow was triggered through its webhook. The test account used for screenshots was a local development account; its credentials are not reproduced here.

## Quality gates

Table: Static checks

| Area | Tool | Enforced in CI |
| --- | --- | --- |
| Python lint and format | ruff (`ruff check`, `ruff format --check`) | Yes |
| Python types | mypy | Yes |
| TypeScript lint | ESLint with `eslint-config-next` | Yes |
| TypeScript types | `tsc` (TypeScript 6) | Yes |
| Formatting (web) | Prettier (`pnpm format:check`) | Yes |
| Migrations apply cleanly | `alembic upgrade head` on a fresh database | Yes |

The CI workflow (`.github/workflows/ci.yml`) runs on pushes to `main` and on pull requests, with two jobs: **web** (install with a frozen lockfile, format check, then lint, typecheck, test and build for the web app and shared types) and **api** (PostgreSQL with pgvector and Redis as service containers; `uv sync --frozen`, ruff, mypy, migrations, then the full pytest suite including integration tests). Its permissions are read-only.

## The test suite

> **Internal evidence.** From `sources/audit/07-tests.md`, collected on 2026-12-08:
> - **API:** 341 pytest tests in 43 files — 25 integration files and 18 unit files; the full suite **passed** (341 passed), with integration tests running against real PostgreSQL and Redis.
> - **Web:** 152 Vitest tests in 25 files — **passed**.
> - **Shared types:** 43 tests in 11 files — **passed**.
> In total **536 automated tests**.

Integration tests create and drop a separate `nexus_test` database on the same server, run all migrations into it and use Redis database 15, so development data is never touched.

Table: Largest API test files

| File | Tests | Covers |
| --- | --- | --- |
| `unit/test_security.py` | 34 | Password hashing and policy, JWTs, cookies, tokens |
| `unit/test_agents_and_tools.py` | 32 | Templates, tool registry, action policy, system prompt order |
| `unit/test_governance.py` | 17 | Approval hashing, SSRF targets, keys |
| `integration/test_tenancy.py` | 16 | RLS isolation, 404s, grants, append-only audit |
| `integration/test_runtime.py` | 14 | Engine loop, limits, delegation, denial, cancellation |
| `unit/test_gemini_provider.py` | 14 | Gemini translation, schema reduction, retries, error mapping |
| `unit/test_errors_and_middleware.py` | 14 | Error envelope, headers, origin check |
| `integration/test_crm_knowledge.py` | 12 | CRM, knowledge, agent reads and writes |
| `unit/test_ai_provider.py` | 12 | Provider router, catalog |
| `unit/test_finance_calc.py` | 12 | Exact money arithmetic |
| `integration/test_agents.py` | 11 | Agent registry, versions, test runs |
| `integration/test_auth.py` | 11 | Sign-in, refresh rotation, rate limits |
| `integration/test_approvals.py` | 10 | Approval gateway end to end |

The complete list of test files with their test names is in Appendix I.

### How the agent runtime is tested without a model

Runtime tests use a **scripted provider**: a fake implementation of the provider interface that returns a predetermined sequence of model turns (for example "call `crm.search_contacts`, then call `drafts.create`, then answer"). This makes runs deterministic and lets tests assert exactly which tool calls, approvals, events and failures occur — including delegation, limits, refusals and cancellations. Integration providers (Google, Microsoft, Slack, HubSpot, QuickBooks) are replaced with fakes in the same way.

## What the tests prove — and what they do not

> **Analysis.** The suite is broad and well aimed: it tests the **security and governance properties** that matter most (tenant isolation, role rules, payload-bound approvals, idempotent execution, append-only records, exact money) against a real PostgreSQL database rather than mocks. That is the right priority for this product.

Its limits should be equally clear:

- **Model behaviour is not tested.** Scripted providers prove that the engine handles any model output correctly; they say nothing about whether a real model produces good outputs (Chapter 28).
- **Real integrations are not tested.** OAuth providers are faked; no test calls Google, Microsoft, Slack, HubSpot or QuickBooks.
- **No end-to-end browser tests.** Web tests are component tests with jsdom; there is no Playwright-style test of the running application.
- **No load, soak or chaos tests**; no measurement of performance under concurrency.
- **No coverage measurement** is configured, so the share of code exercised is unknown.
- **No security testing** beyond unit and integration tests (no penetration test, fuzzing or dependency audit).
- **CI runs were not observed** for this book, which did not use GitHub; the suite was run locally.

## Status

Table: Development and testing status

| Aspect | Status |
| --- | --- |
| Documented local setup and containerised alternative | Implemented and verified (used for this book) |
| Static checks and CI definition | Implemented (CI runs not observed) |
| 536 automated tests, all passing locally on 2026-12-08 | Implemented and verified |
| Model-quality evaluation, browser end-to-end tests, load tests, coverage | Not implemented |
