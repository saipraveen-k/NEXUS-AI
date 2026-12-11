# Architecture overview

NEXUS AI is a multi-tenant business operating system. People and AI agents work on the same
organization-scoped data, and every consequential action goes through a human approval.

Related documents:

- [Request and agent flows](flows.md): sequence diagrams for sign-in, tasks, approvals, workflows
  and imports
- [Data model](data-model.md): entity-relationship diagrams for every table
- [Roadmap](roadmap.md): what is done and what is planned
- [Security](../security/README.md) and [API reference](../api/README.md)

## System context

```mermaid
flowchart LR
    person([Person in a browser])

    subgraph nexus["NEXUS AI"]
        web["Next.js web app<br/>apps/web"]
        api["FastAPI API<br/>apps/api"]
        worker["Worker<br/>python -m app.worker"]
        pg[("PostgreSQL 17<br/>row-level security")]
        redis[("Redis 8<br/>rate limits, caches")]
    end

    claude["AI providers<br/>Claude (Anthropic), Gemini (Google)"]
    providers["Google, Microsoft 365, Slack,<br/>HubSpot, QuickBooks"]
    hooks["Customer webhook endpoints"]
    smtp["SMTP server"]

    person -->|HTTPS, cookies| web
    web -->|"/api/v1 proxy"| api
    api --> pg
    api --> redis
    worker --> pg
    worker --> redis
    api -->|agent tests| claude
    worker -->|agent runs| claude
    api -->|OAuth, approved actions| providers
    worker -->|polling, scheduled imports| providers
    api -->|"signed webhooks (approved)"| hooks
    api -->|verification, notices| smtp
```

The browser only talks to the web app. The web app holds no secrets and forwards `/api/v1/*` to
the API with an allowlist of headers. API keys, OAuth tokens and webhook secrets stay in the API
and the database (encrypted).

Model calls go through a provider router (`app/ai/router.py`). Each agent version names a model;
the model's `provider` in the catalog (`app/ai/catalog.py`) decides whether Claude
(`anthropic_provider.py`) or Gemini (`openai_compat_provider.py`, Google's OpenAI-compatible
endpoint) answers. Both share one message format, so the runtime, tools, approvals and audit
work the same either way. `web.search` and `web.fetch` run on Claude's servers, so agents on a
Gemini model can't use them; built-in agents created while only Gemini is connected start on
`gemini-3.6-flash` without those tools.

## Shape: a modular monolith plus workers

The backend is one FastAPI application with clear module boundaries, plus any number of worker
processes running the same code. It is not a set of microservices.

```mermaid
flowchart TB
    subgraph web["apps/web (Next.js 16)"]
        pages["App Router pages<br/>src/app"]
        comps["Feature components<br/>src/components"]
        proxy["API proxy<br/>src/app/api/v1"]
        guard["Auth redirect and refresh<br/>src/proxy.ts"]
    end

    subgraph shared["packages/shared-types"]
        zod["Zod schemas for every API response"]
    end

    subgraph api["apps/api (FastAPI)"]
        routes["Routes<br/>app/api/v1/routes"]
        deps["Auth, tenancy, roles<br/>app/api/deps.py"]
        services["Business services<br/>app/services"]
        runtime["Agent runtime<br/>app/runtime"]
        tools["Tools and policy<br/>app/tools"]
        ai["Model provider<br/>app/ai"]
        integ["OAuth and webhooks<br/>app/integrations"]
        models["SQLAlchemy models<br/>app/models"]
    end

    comps --> zod
    pages --> comps
    comps --> proxy
    proxy --> routes
    routes --> deps --> services
    services --> models
    runtime --> tools
    runtime --> ai
    tools --> services
    tools --> integ
    services --> integ
```

| Boundary         | Location                    | Responsibility                                                        |
| ---------------- | --------------------------- | --------------------------------------------------------------------- |
| Web app          | `apps/web`                  | Pages, design system, same-origin API proxy. No secrets or rules.     |
| Shared contracts | `packages/shared-types`     | Zod schemas; every API response is validated before it is rendered    |
| API              | `apps/api/app/api`          | Routes, authentication, organization context, role checks             |
| Services         | `apps/api/app/services`     | Business logic for each module, audit entries, plan limits            |
| Agent runtime    | `apps/api/app/runtime`      | Task execution, tool loop, delegation, workflows, inbound triggers    |
| Tools            | `apps/api/app/tools`        | Tool specs with action levels, registry and the policy engine         |
| Model access     | `apps/api/app/ai`           | Model catalog and the provider router (Claude, Gemini)                |
| Model routing    | `apps/api/app/intelligence` | [NAIE](naie.md): chooses the model, budgets, failover, escalation     |
| Integrations     | `apps/api/app/integrations` | OAuth framework, provider catalog, signed outbound webhooks           |
| Worker           | `apps/api/app/worker.py`    | Claims tasks, advances workflows, polls inboxes, runs scheduled syncs |
| Database         | `apps/api/migrations`       | Alembic revisions 0001–0022, including every RLS policy               |

`services/agent-runtime`, `services/workers` and `packages/agent-contracts` are placeholders. The
runtime and worker live in `apps/api`, so they share models, policies and tests with the API.

## Modules

```mermaid
mindmap
  root((NEXUS AI))
    Platform
      Accounts and two-factor
      Organizations and roles
      Plans and usage
      Audit log and export
      Backups
    AI
      Versioned agents
      Industry packs
      Tasks and runs
      Approvals
      Workflows
    Intelligence
      CRM and referrals
      Knowledge base
      Finance
      Marketing
      Operations
      Executive
    Integrations
      Google Workspace
      Microsoft 365
      Slack
      HubSpot
      QuickBooks
      Webhooks
```

## Tenant isolation

Isolation is enforced three times, all in the backend:

```mermaid
flowchart LR
    req["Request with<br/>X-Organization-ID"] --> jwt{"Valid access token<br/>and live session?"}
    jwt -- no --> e401["401"]
    jwt -- yes --> member{"Member of this<br/>organization?"}
    member -- no --> e404["404, no hint that it exists"]
    member -- yes --> mfa{"Organization requires<br/>two-factor and user lacks it?"}
    mfa -- yes --> e403a["403 two_factor_required"]
    mfa -- no --> role{"Role high enough<br/>for this route?"}
    role -- no --> e403b["403"]
    role -- yes --> tx["Tenant transaction:<br/>SET LOCAL ROLE nexus_app<br/>app.user_id, app.org_id"]
    tx --> rls[("RLS policies decide<br/>which rows exist")]
```

- **Tenant sessions** (`app/db/session.py`) switch to the `nexus_app` role and set `app.user_id`
  and `app.org_id` at the start of every transaction. Every tenant table has a policy of the
  form `organization_id = app_current_org_id() AND organization_id IN (SELECT app_user_org_ids())`.
  Admin-only writes use `app_has_org_role(...)`.
- **System sessions** bypass RLS. They are used only for authentication and for the worker to
  find due work, which it then runs in a tenant session as the responsible person.
- Audit entries are written in the same transaction as the change they record.
- Some records can't be edited or deleted by the application role: audit entries and import runs
  are insert-only, approval payloads are immutable, and ledger entries can only be voided (with
  who and why), never changed.

Roles, from most to least privileged: `owner`, `admin`, `member`, `viewer`.

## AI layer

```mermaid
flowchart LR
    task["Task"] --> exec["Executor<br/>loads agent version,<br/>delegates, history"]
    exec --> engine["Engine loop<br/>model turn, tool calls"]
    engine --> naie["NAIE<br/>chooses the model"] --> provider["Provider router<br/>Claude or Gemini"]
    engine --> policy{"Policy engine"}
    policy -- "Level 0 read" --> run["Run the tool"]
    policy -- "Level 1 internal" --> l1{"Organization allows<br/>auto-run?"}
    l1 -- yes --> run
    l1 -- no --> approval["Create approval"]
    policy -- "Level 2 external" --> approval
    policy -- "not allowlisted" --> deny["Deny"]
    engine --> rec["Recorder<br/>runs, tool calls,<br/>events, usage"]
```

- **Agents** are `agents` plus immutable `agent_versions` (instructions, model, effort, tools,
  limits). Editing creates a new version, and each run records the version it used.
- **Action levels**: Level 0 tools read; Level 1 tools change internal data; Level 2 tools act
  outside NEXUS (send email, post to Slack, create a calendar event, call a webhook). The model
  can't change a decision: the backend computes it from the tool's level, the version's allowlist
  and the organization's policy.
- **Delegation**: a Supervisor at depth 0 can delegate to other agents; delegated agents can't
  delegate further.
- **Untrusted content**: documents, emails, web pages and trigger payloads reach the model fenced
  and labelled as data. They can't change policies or tool permissions.
- **Model choice**: [NAIE](naie.md) picks a model for each agent run, within the organization's
  policy and budget. Agents set to a fixed model keep it.
- **Plan limits**: model calls stop once the organization's monthly token limit is reached.

## Background worker

One loop per process; run as many processes as needed.

```mermaid
flowchart TB
    start([Worker loop]) --> reap{"Half a lease<br/>since last reap?"}
    reap -- yes --> reapdo["Fail tasks with<br/>expired leases"]
    reap -- no --> tick
    reapdo --> tick{"2 s since last<br/>workflow tick?"}
    tick -- yes --> wf["start_due_schedules<br/>poll_inbound<br/>run_due_syncs<br/>advance_runs"]
    tick -- no --> claim
    wf --> claim["Claim a queued task<br/>FOR UPDATE SKIP LOCKED"]
    claim -- task --> runtask["Run it in a slot,<br/>renewing the lease"]
    claim -- none --> wait["Wait poll interval"]
    runtask --> start
    wait --> start
```

`SKIP LOCKED` claims and unique indexes mean several workers never run the same task, workflow
step or scheduled sync twice.

## Web app

```mermaid
flowchart LR
    browser["Browser"] --> mw["src/proxy.ts<br/>no cookies: /sign-in<br/>expired access: refresh"]
    mw --> layout["(app)/layout.tsx<br/>GET /users/me"]
    layout --> provider["SessionProvider<br/>user, active organization, role"]
    provider --> page["Page and components<br/>TanStack Query + Zod"]
    page --> apiproxy["/api/v1 proxy<br/>cookies, Origin,<br/>X-Organization-ID"]
    apiproxy --> fastapi["FastAPI"]
```

- The navigation registry (`src/config/navigation.ts`) drives the sidebar, breadcrumbs and
  command palette. A test checks that every entry has a real page.
- Design tokens are CSS variables in `src/app/globals.css`, mapped into Tailwind v4. Components
  use semantic classes such as `bg-surface` and `text-fg-muted`.
- Empty states are honest: a missing figure shows "—" with an explanation, never sample data.
- The active organization is stored in a non-sensitive cookie (`nexus_org`). The API re-checks
  membership on every request, so a tampered value only produces 404s.

## API conventions

- Routes are versioned under `/api/v1`. The app factory (`app/main.py: create_app`) takes
  explicit `Settings`, so tests build isolated apps.
- Settings come from the environment. Database and Redis URLs have no defaults, so a
  misconfigured deployment fails at startup.
- Every error is `{"error": {code, message, request_id, details}}`. Unhandled exceptions return a
  generic 500.
- `X-Request-ID` is accepted when safe, otherwise generated, and is bound to every log line.
- `/health` checks liveness; `/health/ready` checks PostgreSQL, the pgvector extension and Redis.
- pgvector is installed for planned semantic search, but no table has a vector column yet.
  Knowledge search today is PostgreSQL full-text search (`knowledge_chunks.search_vector`).

## Deployment

```mermaid
flowchart LR
    subgraph compose["docker-compose.yml"]
        pgc[("postgres<br/>pgvector/pgvector:pg17")]
        rc[("redis")]
        apic["api<br/>alembic upgrade head,<br/>then uvicorn"]
        wc["worker<br/>scale with --scale worker=N"]
        webc["web"]
    end
    webc --> apic
    apic --> pgc
    apic --> rc
    wc --> pgc
    wc --> rc
```

Locally, `pnpm infra:up` starts only PostgreSQL and Redis, and `pnpm dev` runs the web app and
API on the host. Backups are covered in [backup and restore](../operations/backup-and-restore.md).
