# Roadmap

Delivery is phase by phase and task by task. Module `phase` values in
`apps/web/src/config/navigation.ts` refer to this document.

## Phase 1: Foundation

| Task | Scope                                                                                                                                                                                                                    | Status   |
| ---- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | -------- |
| 001  | Monorepo, pnpm/Turbo, Next.js shell + design system, FastAPI foundation, PostgreSQL/pgvector, Redis, Docker Compose, health endpoints, lint/test, docs                                                                   | **Done** |
| 002  | Authentication (argon2id, JWT + rotating refresh sessions), organizations and onboarding, RBAC, PostgreSQL RLS tenant isolation, audit log, members/settings/audit UI                                                    | **Done** |
| —    | Email verification, password reset and change (SMTP email with honest delivery status), optional verified-email requirement for invitations                                                                              | **Done** |
| 003  | Claude provider (refusal fallbacks, effort), model catalog, tool framework and action-level policy engine, versioned agent registry with RLS, 10 agent templates, agent studio UI, real test runs, usage records         | **Done** |
| 004  | Agent runtime (policy-checked tool loop, Supervisor delegation, limits, cancellation), durable background worker, tasks/runs/tool-calls/events with RLS, tasks API, AI Command Center, Tasks page, live dashboard counts | **Done** |
| 005  | Approval gateway (payload-hash-bound approvals, expiry, idempotent execution), Level 1 org policy, signed outbound webhooks with SSRF guard, drafts, integrations catalog, Approvals inbox UI                            | **Done** |

## Phase 2: Agent platform

| Scope                                                                                                                  | Status   |
| ---------------------------------------------------------------------------------------------------------------------- | -------- |
| Agent versioning, studio, Supervisor delegation, persistent execution state (Tasks 003–004)                            | **Done** |
| Team management: invitation links, role changes with owner protection, removal and leaving; Roles & Permissions matrix | **Done** |
| Agent Activity page (run statistics per agent) and Usage page (tokens per day/model/source, estimated cost)            | **Done** |
| Workflow foundation: manual, schedule and webhook triggers; sequential agent steps with conditions; run history        | **Done** |

## Phase 3: Business intelligence

| Scope                                                                                                                                                           | Status                                          |
| --------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------- |
| CRM: contacts, append-only interaction history, deal pipeline with exact per-currency totals, BNI-style referrals with partner summary, follow-ups, agent tools | **Done**                                        |
| Sales and Customer Intelligence pages                                                                                                                           | **Done**                                        |
| Knowledge base: text uploads and pasted text, sections, keyword search with citations, agent search tool                                                        | **Done**                                        |
| Semantic (vector) search with pgvector                                                                                                                          | Planned (needs an embeddings provider)          |
| Research page with saved reports (research runs today as Research Agent tasks)                                                                                  | Planned                                         |
| PDF (pypdf) and Word (.docx) text extraction; scans without a text layer are refused (no OCR)                                                                   | **Done**                                        |
| Finance: append-only ledger with admin voids, CSV import with preview, per-currency summaries, monthly budgets, invoices with exact tax, read-only agent tools  | **Done**                                        |
| Finance Intelligence page                                                                                                                                       | **Done**                                        |
| QuickBooks Online import into the ledger (Phase 4)                                                                                                              | **Done** (needs an Intuit app)                  |
| Multi-currency conversion with exchange rates people record (no rate feed)                                                                                      | **Done**                                        |
| Bank feeds, Xero                                                                                                                                                | Planned (needs providers)                       |
| Marketing: campaigns, content review bound to a content hash, calendar, recorded results with sources, agent read and draft tools                               | **Done**                                        |
| Marketing Intelligence page                                                                                                                                     | **Done**                                        |
| Posting to social networks and email platforms, importing channel analytics                                                                                     | Planned (Phase 4, through the approval gateway) |
| Operations: measured task, approval and workflow health, time per step, cross-module backlog, rule-based findings, agent read tools                             | **Done**                                        |
| Operations Intelligence page                                                                                                                                    | **Done**                                        |
| Executive: cross-module figures with scopes, rule-based risks, AI briefings tied to a hashed snapshot, unverified-number check, agent read tool                 | **Done**                                        |
| Executive Intelligence page                                                                                                                                     | **Done**                                        |

## Phase 4: Integrations

| Scope                                                                                                                               | Status                                 |
| ----------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------- |
| Signed outbound webhooks through the approval gateway (Task 005)                                                                    | **Done**                               |
| OAuth connection framework: single-use state, PKCE, encrypted tokens, refresh, revoke on disconnect, honest status with setup steps | **Done**                               |
| Google Workspace: Gmail search/read, send with approval; Calendar list, create with approval                                        | **Done** (needs a Google OAuth app)    |
| Slack: list and read channels, post with approval                                                                                   | **Done** (needs a Slack app)           |
| Connected Apps page: connect, reconnect, disconnect, granted permissions                                                            | **Done**                               |
| Microsoft 365: Outlook mail search/read, send with approval; calendar list, create with approval                                    | **Done** (needs a Microsoft Entra app) |
| WhatsApp Business                                                                                                                   | Planned                                |
| HubSpot import: contacts and deals into the CRM, add and fill only                                                                  | **Done** (needs a HubSpot app)         |
| QuickBooks Online import: payments, sales receipts, purchases into the ledger                                                       | **Done** (needs an Intuit app)         |
| Scheduled HubSpot and QuickBooks imports (every 6 h to 7 days, re-checks the admin who set it up)                                   | **Done** (needs the connection)        |
| Xero; two-way CRM/accounting sync                                                                                                   | Planned                                |
| Inbound triggers: a new Gmail/Outlook email or Slack channel message starts a workflow (polled)                                     | **Done** (needs the connection)        |

## Phase 5: Enterprise and commercialization

| Scope                                                                                                                     | Status                                     |
| ------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------ |
| Hardening: JWT signing-key rotation, credential re-encryption command, API security headers, API-wide rate limit          | **Done**                                   |
| Plans (Free, Team, Business) with enforced limits on members, agents, workflows, documents and monthly tokens; usage card | **Done** (plan set by an operator command) |
| Billing (payment provider, self-serve plan changes)                                                                       | Planned                                    |
| Two-factor sign-in (authenticator app, recovery codes)                                                                    | **Done**                                   |
| Organization-enforced two-factor; signed-in devices with sign-out; audit log CSV export                                   | **Done**                                   |
| Adaptive model routing between Gemini and Claude ([NAIE](naie.md))                                                        | **Done** (live trial pending)              |
| SSO (SAML/OIDC), advanced RBAC                                                                                            | Planned                                    |
| Industry packs (agents and workflows); backup, restore and restore-drill scripts                                          | **Done**                                   |
| Envelope encryption with a KMS                                                                                            | Planned                                    |
