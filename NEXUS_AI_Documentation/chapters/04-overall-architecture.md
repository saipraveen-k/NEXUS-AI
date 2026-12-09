# Overall Architecture

This chapter documents the architecture as it exists in the local workspace, view by view. Each view has a diagram, an explanation and the files that implement it. Where a view belongs more naturally to a later chapter, the diagram is presented there and cross-referenced here, so that no figure is printed twice.

## Architectural style: a modular monolith with workers

NEXUS AI is a **modular monolith**. One Python codebase (`apps/api`) provides both the HTTP API (FastAPI under uvicorn) and the background worker (`python -m app.worker`). The two kinds of process share the same SQLAlchemy models, services, tool registry, policy engine and tests; they differ only in their entry points. The web application (`apps/web`, Next.js 16) is a separate deployable that never talks to the database or to the AI providers directly.

> **Internal evidence.** The folders `services/agent-runtime`, `services/workers` and `packages/agent-contracts` exist but contain only README files that say the runtime and the worker live in `apps/api` (feature F-97, *Not implemented*). The modular-monolith decision is recorded in `docs/architecture/overview.md`.

> **Analysis.** For a product at this stage the monolith is the right choice. It keeps the policy engine, the approval gateway and row-level security in one transaction boundary, which is where the platform's safety properties live. Splitting the runtime into a separate service would add a network boundary across which tenant context and approval state would have to be re-established and re-verified. The cost is that the API and the worker scale together in code but separately in deployment, which the design already allows (any number of workers can run side by side; see [[fig:repo-overview-background-worker]]).

## View 1 — High-level architecture

![People use the Next.js web app; the app proxies `/api/v1` to FastAPI; the API and the worker share PostgreSQL (39 tables, row-level security) and Redis; the worker runs agents against Gemini or Claude and runs workflows, schedules, polling and imports; external actions leave only through the approval gateway. Source: `docs/architecture/overview.md` and the code paths in this chapter.](../diagrams/svg/new-high-level-architecture.svg "High-level architecture")

[[fig:new-high-level-architecture]] shows six runtime components:

Table: Runtime components

| Component | Process | Responsibility | Entry point |
| --- | --- | --- | --- |
| Web app | Node.js (Next.js 16) | Pages, components, same-origin API proxy, auth redirect and token refresh | `apps/web/src/app`, `apps/web/src/proxy.ts` |
| API | Python (FastAPI, uvicorn) | 164 routes: authentication, tenancy, roles, module services, approvals | `apps/api/app/main.py`, `app/api/v1/routes/` |
| Worker | Python (`python -m app.worker`) | Claims tasks, runs agents, advances workflows, polls inboxes, runs scheduled imports | `apps/api/app/worker.py` |
| PostgreSQL 17 | Database | All state; row-level security; pgvector installed but unused | `docker-compose.yml` (`pgvector/pgvector:pg17`) |
| Redis 8 | Cache | Rate limits | `apps/api/app/core/rate_limit.py` |
| Mailpit (development) | SMTP sink | Receives verification and reset emails locally | `docker-compose.yml` |

External services are the AI providers (Anthropic, Google Gemini), the OAuth providers (Google, Microsoft, Slack, HubSpot, Intuit QuickBooks), customer webhook endpoints and an SMTP server.

## View 2 — Frontend architecture

![The request path inside the web app: `src/proxy.ts` redirects signed-out visitors and refreshes expired access tokens; `(app)/layout.tsx` loads `/users/me`; `SessionProvider` holds the user, active organization and role; pages fetch with TanStack Query and validate with Zod; `/api/v1` is proxied to FastAPI. Source: `docs/architecture/overview.md` (web app diagram), rendered unchanged.](../diagrams/svg/repo-overview-web-app.svg "Frontend architecture")

The frontend is a Next.js App Router application with 32 pages in four route groups — `(auth)`, `(account)`, `(onboarding)` and `(app)` — plus the catch-all proxy route `app/api/v1/[...path]/route.ts`. Navigation and module metadata (titles, descriptions, phases, required capabilities) come from one file, `apps/web/src/config/navigation.ts`. Modules that are not built render a shared `ModulePage` component that says "Planned · Phase *n*" and never shows sample data.

Three design decisions shape the frontend:

1. **No secrets in the browser.** There are no `NEXT_PUBLIC_` environment variables. The browser holds only HttpOnly cookies; every API call goes to the same origin and is forwarded server-side with the cookies, the `Origin` header and the `X-Organization-ID` header.
2. **Typed contracts at the boundary.** Every API response is validated against a Zod schema in `packages/shared-types` (43 tests), so a backend change that breaks the contract fails loudly in the browser rather than rendering wrong data.
3. **Server state in TanStack Query.** Components fetch and cache through TanStack Query; the session context (`SessionProvider`) is the only global client state.

## View 3 — Backend architecture

![Inside the monolith: routes depend on `api/deps.py` for authentication, tenancy and roles, then call business services; the agent runtime uses the tool registry and policy, which call services and integrations; the model provider layer sits under the runtime. Source: `docs/architecture/overview.md`, rendered unchanged.](../diagrams/svg/repo-overview-shape-a-modular-monolith-plus-workers.svg "Backend architecture: a modular monolith plus workers")

Table: Backend packages under `apps/api/app/`

| Package | Responsibility | Examples |
| --- | --- | --- |
| `api/` | Route handlers and dependencies | `api/deps.py` (`current_user`, `require_role`, tenant session), `api/v1/routes/*.py` |
| `core/` | Cross-cutting infrastructure | `config.py`, `security.py`, `middleware.py`, `rate_limit.py`, `crypto.py`, `money.py`, `fx.py`, `totp.py`, `plans.py`, `errors.py` |
| `db/` | Engine and sessions | `db/session.py` (`tenant_session`, `system_session`) |
| `models/` | SQLAlchemy models | `task.py`, `agent.py`, `governance.py`, `crm.py`, `finance.py`, `marketing.py`, `workflow.py`, `integration.py` |
| `schemas/` | Pydantic request and response models | `agents.py` (`AgentConfig`, `AgentLimits`), `workflows.py` |
| `services/` | Business logic and deterministic calculations | `crm.py`, `finance.py`, `imports.py`, `marketing.py`, `operations.py`, `executive.py`, `approvals.py`, `knowledge.py` |
| `agents/` | Agent registry, templates, industry packs | `service.py`, `templates.py`, `industry.py` |
| `runtime/` | Task execution, agent loop, workflows, inbound triggers | `executor.py`, `engine.py`, `recorder.py`, `workflows.py`, `inbound.py` |
| `tools/` | Tool registry, handlers, policy | `registry.py`, `builtin.py`, `business.py`, `finance.py`, `google.py`, `microsoft.py`, `slack.py`, `policy.py` |
| `ai/` | Provider-neutral model interface and providers | `provider.py`, `router.py`, `catalog.py`, `anthropic_provider.py`, `openai_compat_provider.py`, `prompts.py` |
| `integrations/` | OAuth, webhooks, connector catalog | `oauth.py`, `webhooks.py`, `catalog.py` |

The layering rule visible in the code is: routes call services; services own SQL; tools call services (never raw SQL in a handler where a service exists); the runtime calls tools only through the policy engine. This keeps every business rule in one place, whether a person or an agent triggers it.

## View 4 — Frontend-to-backend communication

![Every API request passes through middleware (request id, security headers, origin check, 600 requests per minute), authentication (access token to live session), organization membership (404 if not a member), the organization's two-factor policy and `require_role`, then runs in a tenant transaction where row-level security filters every query. Source: `core/middleware.py`, `api/deps.py`, `db/session.py`.](../diagrams/svg/new-request-pipeline.svg "Request pipeline from browser to database")

The sequence in [[fig:new-request-pipeline]] is the backbone of the platform's security. Three details deserve emphasis:

- **The organization is chosen per request**, by the `X-Organization-ID` header, not stored in the session. A person who belongs to two organizations can switch between them without signing in again, and a request for an organization the person does not belong to returns 404 rather than 403, so the existence of other organizations is not revealed.
- **Authorization happens twice**: once in Python (`require_role(minimum)` on 72 routes and in-handler checks for owner/admin actions), and again in PostgreSQL, where the tenant transaction runs as the non-privileged role `nexus_app` with `app.user_id` and `app.org_id` set by `set_config(…, true)`. Even a bug in a route handler cannot read another tenant's rows.
- **Errors have one shape**: `{"error": {"code", "message", "request_id", "details"}}` (`core/errors.py`), and upstream provider errors are mapped to safe messages without secrets or raw upstream text.

## View 5 — Database architecture and tenant isolation

![How a request becomes a tenant transaction: invalid tokens get 401, non-members get 404, missing two-factor gets 403 `two_factor_required`, an insufficient role gets 403; otherwise the transaction runs as `nexus_app` with the user and organization set, and row-level security policies decide which rows exist. Source: `docs/architecture/overview.md`, rendered unchanged.](../diagrams/svg/repo-overview-tenant-isolation.svg "Database architecture: tenant isolation")

PostgreSQL holds all state: 39 application tables, 33 with an `organization_id` column, 35 with row-level security and 112 policies. The four authentication tables (`auth_sessions`, `auth_refresh_tokens`, `user_tokens`, `user_mfa`) have no RLS and **no grants at all** to `nexus_app`, so a tenant session cannot read them even by mistake. Money is stored as integer minor units with a currency code; audit entries, import runs and run events are insert-only; ledger entries can only be voided. Chapter 22 documents every table, the entity-relationship diagrams (the entity-relationship diagrams in Chapter 22) and the RLS design, including the important caveat that RLS is not `FORCE`d and therefore depends on the role switch.

## View 6 — AI provider and agent execution architecture

![A task goes to the executor, which loads the agent version, delegates and history; the engine loop calls the provider router (Claude or Gemini) and sends every tool request through the policy engine, which runs Level 0 tools, runs or gates Level 1 tools by organization setting, and always gates Level 2 tools behind an approval. Source: `docs/architecture/overview.md` (AI layer), rendered unchanged.](../diagrams/svg/repo-overview-ai-layer.svg "AI provider and agent execution architecture")

The AI layer has a provider-neutral interface (`ai/provider.py`: `GenerationRequest`, `Message`, `ToolUse`, `TokenUsage`, `ModelProvider`). `ProviderRouter` (`ai/router.py`) selects the Anthropic provider or the Gemini provider from the `provider` field of the chosen model in `ai/catalog.py`. The same engine loop, policy engine and approval gateway apply whichever provider runs the model. Chapter 9 covers the providers ([[fig:new-provider-router]] shows the router); Chapter 10 traces the full execution sequence ([[fig:repo-flows-running-a-task]]) and the task state machine ([[fig:repo-flows-task-lifecycle]]).

## View 7 — Background worker architecture

![The worker loop: reap expired leases every half lease; every two seconds run the workflow tick (`start_due_schedules`, `poll_inbound`, `run_due_syncs`, `advance_runs`); claim a queued task with `FOR UPDATE SKIP LOCKED`; run it in a slot while renewing the lease; otherwise wait one poll interval. Source: `docs/architecture/overview.md`, rendered unchanged.](../diagrams/svg/repo-overview-background-worker.svg "Background worker loop")

Table: Worker settings (`apps/api/app/core/config.py`)

| Setting | Default | Meaning |
| --- | --- | --- |
| `WORKER_CONCURRENCY` | 2 (max 32) | Tasks run concurrently per worker process |
| Poll interval | 1.0 s | Wait between claim attempts when idle |
| `TASK_LEASE_SECONDS` | 120 | A claimed task's lease; renewed every lease/3 |
| Workflow tick | 2 s | Schedules, inbound polling, due imports, workflow advancement |
| `INBOUND_POLL_INTERVAL_SECONDS` | 120 | Minimum interval between inbox/Slack polls per workflow |

The claim is a single statement — `UPDATE tasks SET … WHERE id = (SELECT id FROM tasks WHERE status = 'queued' AND cancel_requested_at IS NULL ORDER BY created_at FOR UPDATE SKIP LOCKED LIMIT 1) RETURNING id` — so any number of worker processes can run against the same database without coordination. A task whose lease expires is failed as `worker_lost` and is **not** retried automatically, because an agent may already have had effects (Chapter 35).

## View 8 — Integration architecture and system context

![System context: the web app, API, worker, PostgreSQL and Redis inside NEXUS AI; outside it the AI providers (agent runs from the worker, test runs from the API), the OAuth providers (connections and approved actions from the API; polling and scheduled imports from the worker), customer webhook endpoints (signed, approved deliveries) and an SMTP server. Source: `docs/architecture/overview.md`, rendered unchanged.](../diagrams/svg/repo-overview-system-context.svg "System context and integration boundaries")

Integrations fall into four groups: OAuth connections that give agents read tools and approval-gated write tools (Google Workspace, Microsoft 365, Slack); admin-run imports (HubSpot contacts and deals, QuickBooks transactions); signed outbound webhooks; and inbound triggers (a secret workflow webhook URL, plus polled Gmail, Outlook and Slack). Chapter 25 presents the integration ecosystem ([[fig:new-integration-ecosystem]]) and each connector's status. All OAuth connectors are *Requires external credentials or configuration*: they are implemented and tested against mocked provider HTTP but have never been connected to a real provider account in this environment.

## View 9 — Security architecture

![Seven layers of defence, from the application edge (headers, CSP, origin check, rate limit) through identity, authorization, data isolation, agent governance and secrets to accountability (append-only audit log, run events, tested backups). Source: authors' synthesis of `sources/audit/06-security-controls.md`.](../diagrams/svg/new-security-layers.svg "Security architecture in layers")

[[fig:new-security-layers]] groups the 29 security controls that have both code and tests (Appendix H) into layers. The layers are independent: a failure in one does not automatically defeat the next. For example, if a route handler forgot its role check, row-level security would still confine the query to the caller's organization; if a prompt injection persuaded an agent to request an email send, the approval gateway would still hold the action for a person. Chapter 23 documents each control; Chapter 24 analyses threats against them.

## View 10 — Deployment architecture (current)

![What exists today: `docker-compose.yml` runs PostgreSQL (`pgvector/pgvector:pg17`) and Redis, and, with the `app` profile, the API (runs `alembic upgrade head`, then uvicorn), any number of workers and the web app. Source: `docs/architecture/overview.md`, rendered unchanged.](../diagrams/svg/repo-overview-deployment.svg "Current deployment: Docker Compose")

The only deployment configuration in the repository is local: Docker Compose plus Dockerfiles for the API and the web app. There is no `vercel.json`, no infrastructure-as-code, no monitoring configuration and no production environment. The **proposed** production architecture — web on Vercel, API and worker containers on a managed container service, managed PostgreSQL and Redis, a secret manager — is presented in Chapter 34 ([[fig:new-proposed-deployment]]) and is labelled as a proposal everywhere it appears.

## Where each architecture view is drawn

Table: Index of the eleven architecture views

| View | Figure | Chapter |
| --- | --- | --- |
| High-level architecture | [[fignum:new-high-level-architecture]] | 4 |
| Frontend architecture | [[fignum:repo-overview-web-app]] | 4 |
| Backend architecture | [[fignum:repo-overview-shape-a-modular-monolith-plus-workers]] | 4 |
| Frontend-to-backend communication | [[fignum:new-request-pipeline]] | 4 |
| Database architecture | [[fignum:repo-overview-tenant-isolation]]; full ER diagrams in Chapter 22 | 4, 22 |
| AI provider architecture | [[fignum:repo-overview-ai-layer]]; provider router [[fignum:new-provider-router]] | 4, 9 |
| Agent execution architecture | [[fignum:repo-overview-ai-layer]]; sequence [[fignum:repo-flows-running-a-task]]; states [[fignum:repo-flows-task-lifecycle]] | 4, 10 |
| Background worker architecture | [[fignum:repo-overview-background-worker]] | 4 |
| Integration architecture | [[fignum:repo-overview-system-context]]; ecosystem [[fignum:new-integration-ecosystem]] | 4, 25 |
| Security architecture | [[fignum:new-security-layers]]; threat model [[fignum:new-threat-model]] | 4, 23, 24 |
| Production deployment architecture | [[fignum:repo-overview-deployment]] (current); [[fignum:new-proposed-deployment]] (proposed) | 4, 34 |

## Architectural qualities and trade-offs

> **Analysis.** The architecture optimises for *correctness under concurrency and adversarial input* over raw throughput. The evidence is consistent: single-statement claims with `SKIP LOCKED`; conditional `UPDATE … RETURNING` for approvals; advisory locks for plan limits ([[fig:repo-flows-plan-limit-check]]); database-level immutability for approval payloads and audit rows; and row-level security as a second authorization layer. The main trade-offs are (1) a dependence on a correct role switch, because RLS is not forced on table owners; (2) polling rather than push for inbound triggers, which adds up to two minutes of latency and repeated provider calls; and (3) no horizontal partitioning — all tenants share one database, which is appropriate at small scale and would need review at thousands of active tenants. Chapter 35 discusses scaling and Chapter 40 lists these as known risks.
