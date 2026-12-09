# Executive Summary

## What NEXUS AI is

NEXUS AI is a multi-tenant web platform in which a business keeps its operating records — customers, deals, ledger entries, invoices, campaigns, documents — in one place and lets a set of configurable AI agents work on those records under rules the business controls. The product describes itself as "the Autonomous Business Operating System". This book tests that phrase against the code and concludes that a more exact description is: **a governed agent runtime on top of a shared business record, in which every consequential action waits for a person to approve the exact content that will run.**

In plain terms, a business owner can type a request such as "Research our pipeline and prepare a follow-up for Grace Hopper". A worker process picks the request up, runs the chosen agent against a large language model (Anthropic Claude or Google Gemini), lets the agent read the organization's CRM, finance, marketing and knowledge records through permissioned tools, and returns an answer that separates measured facts from analysis. If the agent wants to *do* something — log an interaction, write a draft, send an email, post to Slack, call a webhook — the request becomes an approval card. Nothing happens until a person reviews the exact payload and approves it; the system then executes that payload once, as that person, and records the result in an append-only audit log.

> **Internal evidence.** The agent loop is `apps/api/app/runtime/engine.py`; the policy decision is `evaluate_tool_call` in `apps/api/app/tools/policy.py`; the approval gateway is `apps/api/app/services/approvals.py`; tenant isolation is enforced by PostgreSQL row-level security set up in `apps/api/app/db/session.py` and migrations `0002`–`0020`.

## Why it was built

Small and medium-sized businesses run on many disconnected tools. Official statistics put AI use at roughly one firm in five (19.8% of US businesses in the Census Bureau's Business Trends and Outlook Survey for the period ending 3 May 2026 [E123]; 20.0% of EU enterprises with ten or more employees in 2025 [E127]), and small firms adopt at well under the rate of large ones (17% of small EU enterprises against 55% of large ones [E128]). At the same time, 41% of US small businesses report using six or more technology platforms [E136]. Chapter 2 examines the problem in detail. The short version is that AI assistants that cannot see the business's records give generic advice, and AI assistants that *can* act on those records are dangerous unless their actions are tightly governed. NEXUS AI is an attempt to give a small business both halves: shared records and agents that can use them, with governance designed in rather than added later.

## Who it is for

The intended users are owners and teams of small and medium-sized businesses, professional-service firms, agencies, consultants and members of referral networks such as BNI (Business Network International). The CRM includes a referrals table and a per-partner referral summary tool built for that audience (Chapter 14 and Chapter 29). Four industry packs — professional services, e-commerce, software (SaaS) and real estate — configure agents and workflows for particular sectors (Chapter 21 and Chapter 30). No customers, revenue or market traction exist yet; the platform has never been deployed outside a developer workstation, and this book makes no claims to the contrary.

## Main capabilities

Table: Main capabilities and their verified status (2026-12-08/09)

| Capability | What exists | Status |
| --- | --- | --- |
| Multi-tenant workspace | Organizations, four roles, invitations, two-factor sign-in, signed-in devices, row-level security on 35 tables with 112 policies | Implemented and verified |
| Agent registry | Ten agent templates on one runtime; immutable versions; Agent Studio with test runs | Implemented and verified |
| Agent runtime | Durable worker with leases; policy-checked tool loop with step, token and time limits; live run timeline | Implemented and verified |
| AI providers | Provider router for Claude (4 models) and Gemini (3 models) | Gemini verified live; Claude requires API credits |
| Governance | Three action levels, approval gateway with SHA-256 payload binding, expiry, idempotent execution, append-only audit log | Implemented and verified |
| Workflows | Up to ten agent steps with substring conditions; manual, schedule, webhook, inbound-email and Slack triggers | Manual and webhook verified; inbound triggers require credentials |
| Business modules | CRM and referrals, knowledge base with keyword search and citations, finance ledger with exact money, marketing with hash-bound review, operations and executive intelligence | Implemented (most tested, several verified live) |
| Integrations | Google Workspace, Microsoft 365, Slack, HubSpot import, QuickBooks import, signed webhooks | Implemented and tested with mocked HTTP; require external credentials |
| Planned | Semantic (vector) search, billing, SSO, KMS, WhatsApp, Xero, production deployment | Planned — not implemented |

The complete feature-by-feature inventory of 98 features is in Chapter 39 and Appendix M. Of those, 71 are classified *Implemented and verified*, 2 *Implemented but not independently verified*, 5 *Partially implemented*, 10 *Requires external credentials or configuration*, 8 *Planned* and 2 *Not implemented*.

## The AI workforce concept

The product brief speaks of a "virtual AI workforce". In the code, the workforce is ten **agent templates** — Supervisor, Research, Sales, Customer Success, Marketing, Finance, Operations, Executive, Knowledge and Compliance — defined in `apps/api/app/agents/templates.py`. They are not ten programs. They are ten configurations (instructions, model, effort level, tool allowlist, limits) of a single runtime. An organization adds the agents it wants, edits them in the Agent Studio, and each save creates a new immutable version so every run can be traced to the exact configuration that produced it. The Supervisor is the only agent with extra behaviour: it can delegate a sub-task to any other active agent in the organization, one level deep. Chapter 7 documents every agent; Chapter 8 documents delegation.

## The central architecture

The system is a **modular monolith**: one FastAPI application and one or more worker processes share the same models, services, policy code and tests, backed by PostgreSQL 17 and Redis 8. The Next.js 16 web application talks only to its own origin and proxies `/api/v1/*` to the API, so no secret ever reaches the browser. [[fig:repo-root-nexus-ai]] summarises the shape; Chapter 4 explains every component.

![The repository README's own overview: people use the Next.js web app, which calls the FastAPI API; the worker runs agents against the model providers; PostgreSQL and Redis hold state. Chapter 4 expands every box. Source: `README.md` (Mermaid block), rendered unchanged.](../diagrams/svg/repo-root-nexus-ai.svg "NEXUS AI at a glance")

The diagram shows three properties that recur throughout this book. First, the browser never holds credentials. Second, the worker runs agent work **as the person who created the task**, inside a tenant database session, so row-level security applies to the agent exactly as it does to that person. Third, the only path from an agent to the outside world is through the policy engine and, for anything that changes data or leaves the system, through the approval gateway.

## The autonomy model

NEXUS AI classifies every tool by consequence:

- **Level 0 — read.** Runs automatically if the tool is on the agent's allowlist (28 tools).
- **Level 1 — internal change.** Creating a draft, logging an interaction, setting a follow-up, drafting marketing content. Requires approval unless the organization has switched on `auto_execute_level_1` (4 tools).
- **Level 2 — external action.** Sending email, creating calendar events, posting to Slack, calling a webhook. **Always** requires approval; no setting can change that (6 tools).

Approval is bound to content. When the agent proposes an action, the gateway stores the validated payload together with `SHA-256` of its canonical JSON (tool name included). The reviewer's approval carries the hash they saw; the server recomputes the hash from the stored payload, compares both, and claims the row with a single conditional update, so the action runs at most once and only if nothing changed. The database role used by the application has no permission to update the payload column at all. This is the platform's most distinctive engineering decision, and Chapter 11 and Chapter 26 discuss it at length, including its prior art in payments regulation (PSD2 dynamic linking [E82]), document signing ("what you see is what you sign" [E86]) and code review (GitHub's dismissal of stale approvals [E89]).

## Project maturity

The project is a working, well-tested **pre-production** system:

- **Automated tests:** 341 API tests (173 unit, 168 integration against real PostgreSQL 17 and Redis 8), 152 web tests and 43 shared-type tests, all passing on 2026-12-08; 341 API tests collected again on 2026-12-09.
- **Static checks:** Ruff and mypy (strict) clean across 192 API files; TypeScript and ESLint clean on the web app.
- **Live runs:** On 2026-12-08 the Research and Sales agents ran real tasks on Google `gemini-3.6-flash`. Their answers matched the database (a won deal of $1,234.50; income of $860.88). A two-step workflow produced a draft email that became a pending approval. A restore drill passed four of four checks on 40 tables.
- **Not done:** dependency vulnerability audits, load tests, penetration tests, any production deployment, monitoring, billing and SSO. The Claude provider is implemented and its key was accepted, but the account had no API credits, so no Claude run was possible in this environment.

## Current implementation in one page

Table: Size of the implementation (counted from the code on 2026-12-08/09)

| Measure | Count | Source |
| --- | --- | --- |
| API routes | 164 (13 public) | `sources/audit/02-api-routes.md` |
| Web pages | 32 (plus the API proxy route) | `sources/audit/05-ui-pages.md` |
| Database tables | 39 application tables plus `alembic_version` | `sources/audit/03-database.md` |
| Row-level security | 35 tables, 112 policies | live `pg_policies` |
| Migrations | 20 (head `0020`) | `apps/api/migrations/versions/` |
| Agent templates | 10 | `apps/api/app/agents/templates.py` |
| Registered tools | 38 (28 L0, 4 L1, 6 L2) | `apps/api/app/tools/builtin.py` |
| AI models in catalog | 7 (4 Claude, 3 Gemini) | `apps/api/app/ai/catalog.py` |
| Industry packs | 4 | `apps/api/app/agents/industry.py` |
| Security controls with code and tests | 29 | `sources/audit/06-security-controls.md` |

## Future direction

Chapter 41 sets out a roadmap in four horizons. The immediate priorities are operational rather than functional: deploy a staging environment, add monitoring and dependency audits, and buy Claude credits so the default model can be exercised. Short-term work replaces the substring workflow conditions with structured ones and adds semantic search on the already-installed pgvector extension. Medium-term work adds billing, SSO, KMS-backed key management and the planned WhatsApp and Xero connectors. Long-term research opportunities — organizational memory, agent evaluation, cost-aware model routing and referral matching — are analysed in Chapter 28.

## How to read this book

Parts I–II explain the purpose and the architecture. Parts III–IV cover the agent system and its governance, which are the heart of the platform. Part V walks through each business module with real screenshots. Parts VI–VIII cover data, security and integrations. Part IX places NEXUS AI against current research and competing products. Parts X–XIII discuss applications, technology, operations and the business model. Part XIV records the implementation status, limitations and roadmap. The case studies after Chapter 41 trace complete workflows end to end, and Appendices A–M provide the catalogs a maintainer needs.

Throughout the book, three kinds of statement are kept apart:

> **Internal evidence.** Facts established from the local code, migrations, tests, configuration and live runs, with file paths.

> **External evidence.** Facts from official documentation, academic papers and industry research, cited as [E*n*] against the numbered reference list.

> **Analysis.** Engineering judgement, recommendations and proposals by the authors of this book, labelled as such.
