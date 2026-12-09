# Implementation Status Matrix

This chapter gives the complete, feature-by-feature status of NEXUS AI. It is the reference for every "implemented" or "planned" statement in the book. Each of the 98 features was classified during the implementation audit of 2026-12-08 (`research/IMPLEMENTATION_AUDIT.md`), which records for each one its purpose, frontend, backend, database, API, agent, tool, security and test evidence. Appendix M lists the evidence paths per feature, and the companion workbook *NEXUS_AI_Feature_and_Implementation_Matrix.xlsx* contains the same data in sortable form.

## Classification

Table: Status classifications used throughout the book

| Classification | Meaning |
| --- | --- |
| Implemented and verified | Code present **and** exercised by automated tests and/or a live run on 2026-12-08 (the basis is stated per feature) |
| Implemented but not independently verified | Code present; not executed during the audit |
| Partially implemented | Part of the described capability exists; the gap is stated |
| Requires external credentials or configuration | Code present and tested with mocked provider HTTP; a real run needs OAuth apps or keys the environment lacked |
| Planned | Not implemented; listed as planned in the roadmap or the app |
| Not implemented | Placeholder or absent |
| Proposed future enhancement | Suggested by this book (Chapter 41); not counted as a feature |

## Summary

Table: Feature status by area (98 features)

| Area | Features | Verified | Not indep. verified | Partial | Needs credentials | Planned | Not implemented |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Identity and tenancy | 12 | 11 | 0 | 0 | 0 | 1 | 0 |
| AI layer and agents | 13 | 10 | 0 | 1 | 2 | 0 | 0 |
| Task runtime and worker | 8 | 8 | 0 | 0 | 0 | 0 | 0 |
| Governance and approvals | 8 | 8 | 0 | 0 | 0 | 0 | 0 |
| Workflows | 6 | 4 | 0 | 1 | 1 | 0 | 0 |
| Business modules | 22 | 19 | 0 | 1 | 0 | 2 | 0 |
| Integrations | 11 | 2 | 0 | 0 | 7 | 2 | 0 |
| Administration and operations | 10 | 7 | 0 | 1 | 0 | 2 | 0 |
| Infrastructure and delivery | 8 | 2 | 2 | 1 | 0 | 1 | 2 |
| **Total** | **98** | **71** | **2** | **5** | **10** | **8** | **2** |

> **Internal evidence.** Of the 71 features classified *Implemented and verified*, 23 were exercised in the running application on 2026-12-08 as well as by automated tests, and 48 by automated tests (integration tests against real PostgreSQL 17 and Redis 8) only. The 10 features needing credentials are all integrations or Claude-specific capabilities: the Claude key was valid but the account had no credits, and no OAuth applications were registered.

> **Analysis.** The distribution is typical of a well-built pre-production system: the core platform, governance and business modules are complete and tested; the gaps are external connections that require accounts, deployment, and a few product features explicitly marked as planned. Nothing in the matrix depends on a capability being described more favourably than its evidence allows.

## Identity and tenancy

Table: Feature status — identity and tenancy

| ID | Feature | Status | Basis or limitation |
| --- | --- | --- | --- |
| F-01 | Registration and sign-in (argon2id) | Implemented and verified | Live run and tests; No SSO; no social sign-in |
| F-02 | JWT access tokens + rotating refresh tokens with reuse detection | Implemented and verified | Automated tests |
| F-03 | HttpOnly auth cookies | Implemented and verified | Automated tests |
| F-04 | Email verification and password reset/change | Implemented and verified | Live run and tests; Needs an SMTP server (Mailpit locally) |
| F-05 | Two-factor sign-in (TOTP + recovery codes) | Implemented and verified | Automated tests; No WebAuthn/passkeys |
| F-06 | Organization-enforced two-factor | Implemented and verified | Automated tests |
| F-07 | Signed-in devices (list, revoke, revoke others) | Implemented and verified | Automated tests |
| F-08 | Organizations and onboarding | Implemented and verified | Live run and tests |
| F-09 | Roles (owner, admin, member, viewer) | Implemented and verified | Automated tests; Fixed four roles; no custom roles |
| F-10 | Invitations, role changes, removal, owner protection | Implemented and verified | Automated tests |
| F-11 | PostgreSQL row-level security (tenant isolation) | Implemented and verified | Automated tests; No `FORCE ROW LEVEL SECURITY`: isolation relies on the role switch; system sessions bypass RLS (S-14) |
| F-12 | SSO (SAML/OIDC), advanced RBAC | Planned | Planned; not implemented |

## AI layer and agents

Table: Feature status — ai layer and agents

| ID | Feature | Status | Basis or limitation |
| --- | --- | --- | --- |
| F-13 | Provider router (Claude and Gemini) | Implemented and verified | Live run and tests; No automatic fallback between providers; no cost-aware routing |
| F-14 | Anthropic Claude provider | Requires external credentials or configuration | Key valid but the account had no credits on 2026-12-08, so no live Claude run |
| F-15 | Google Gemini provider (OpenAI-compatible endpoint) | Implemented and verified | Live run and tests; Gemini can't use `web.search`/`web.fetch`; free-tier use may be reviewed by Google |
| F-16 | Model catalog (4 Claude, 3 Gemini models) | Implemented and verified | Live run and tests; Gemini priced at $0 (free tier) in cost estimates |
| F-17 | Versioned agent registry (immutable versions) | Implemented and verified | Live run and tests |
| F-18 | 10 agent templates | Implemented and verified | Live run and tests; Compliance Agent has no tools; only Research and Sales were run live |
| F-19 | Agent Studio (edit, version history, test run) | Implemented and verified | Automated tests; Test run is a single model call without tools |
| F-20 | Tool framework and registry (38 tools) | Implemented and verified | Live run and tests |
| F-21 | Supervisor delegation (depth 0 only) | Implemented and verified | Automated tests; Single level of delegation; Supervisor wasn't run live |
| F-22 | Prompt-injection boundary | Implemented and verified | Automated tests; Reduces but doesn't eliminate prompt-injection risk |
| F-23 | Server-side web search/fetch | Requires external credentials or configuration | Needs Claude with credits |
| F-24 | Token usage and estimated cost | Implemented and verified | Automated tests; Estimate at list price; not billing |
| F-25 | Long-term agent memory | Partially implemented | Only conversation follow-ups; no long-term memory store |

## Task runtime and worker

Table: Feature status — task runtime and worker

| ID | Feature | Status | Basis or limitation |
| --- | --- | --- | --- |
| F-26 | Task submission (per-org hourly limit) | Implemented and verified | Live run and tests |
| F-27 | Durable worker with leases | Implemented and verified | Live run and tests; No automatic retry (by design) |
| F-28 | Policy-checked agent loop with limits | Implemented and verified | Live run and tests |
| F-29 | Run events and live timeline | Implemented and verified | Automated tests; Polling, not push |
| F-30 | Cancel and retry | Implemented and verified | Automated tests; Retry creates a new task |
| F-31 | Tasks page and conversations | Implemented and verified | Automated tests |
| F-32 | Honest "no provider" behaviour | Implemented and verified | Automated tests |
| F-33 | Agent Activity page | Implemented and verified | Automated tests |

## Governance and approvals

Table: Feature status — governance and approvals

| ID | Feature | Status | Basis or limitation |
| --- | --- | --- | --- |
| F-34 | Action levels and policy engine | Implemented and verified | Live run and tests |
| F-35 | Approval gateway with payload hash | Implemented and verified | Live run and tests |
| F-36 | Approval expiry (1–168 h, default 24 h) | Implemented and verified | Automated tests |
| F-37 | Idempotent execution of approved actions | Implemented and verified | Automated tests |
| F-38 | Approvals inbox | Implemented and verified | Automated tests; No mobile/email notification of new approvals |
| F-39 | Organization action policy (Level 1 auto-run, TTL) | Implemented and verified | Automated tests |
| F-40 | Audit log and CSV export | Implemented and verified | Automated tests; No external log shipping |
| F-41 | Internal drafts | Implemented and verified | Automated tests; No test calls the `/drafts` routes directly |

## Workflows

Table: Feature status — workflows

| ID | Feature | Status | Basis or limitation |
| --- | --- | --- | --- |
| F-42 | Multi-step workflows (≤ 10 steps) with conditions | Implemented and verified | Live run and tests; Conditions are substring matches (D-12); max 10 steps |
| F-43 | Manual trigger | Implemented and verified | Live run and tests |
| F-44 | Schedule trigger (every 15 min to 7 days) | Implemented and verified | Automated tests; Interval only (15 min–7 days), no cron expressions |
| F-45 | Webhook trigger (secret URL, 16 KB, rate-limited) | Implemented and verified | Automated tests |
| F-46 | Inbound email (Gmail, Outlook) and Slack triggers (polled every 120 s) | Requires external credentials or configuration | Polled every 120 s; needs connected accounts |
| F-47 | Visual workflow builder | Partially implemented | No drag-and-drop canvas |

## Business modules

Table: Feature status — business modules

| ID | Feature | Status | Basis or limitation |
| --- | --- | --- | --- |
| F-48 | Dashboard (overview) | Implemented and verified | Live run and tests |
| F-49 | AI Command Center | Implemented and verified | Automated tests |
| F-50 | CRM contacts and append-only interactions | Implemented and verified | Live run and tests; No company/account object separate from contacts |
| F-51 | Deals and pipeline (exact per-currency totals) | Implemented and verified | Live run and tests |
| F-52 | Follow-ups | Implemented and verified | Automated tests |
| F-53 | Referrals (BNI-style) and partner summary | Implemented and verified | Automated tests; No automatic referral matching |
| F-54 | Sales and Customer Intelligence pages | Implemented and verified | Automated tests |
| F-55 | Knowledge base: text, PDF and DOCX uploads, sections | Implemented and verified | Automated tests; No OCR; original files not stored |
| F-56 | Keyword search with citations | Implemented and verified | Automated tests; Keyword (full-text) only |
| F-57 | Semantic (vector) search | Planned | Planned: no vector column, no embeddings |
| F-58 | Finance ledger with admin voids | Implemented and verified | Live run and tests |
| F-59 | CSV import with preview | Implemented and verified | Automated tests |
| F-60 | Budgets, receivables, invoices with exact tax | Implemented and verified | Automated tests; No invoice sending or payments |
| F-61 | Multi-currency with recorded exchange rates | Implemented and verified | Automated tests; Rates are entered by people; no live feed |
| F-62 | Finance Intelligence page | Implemented and verified | Automated tests |
| F-63 | Marketing campaigns, content, hash-bound review, calendar, recorded results | Implemented and verified | Automated tests; Results are entered by people |
| F-64 | Publishing to social/email platforms, channel analytics import | Planned | Planned |
| F-65 | Operations Intelligence (health, backlog, rule-based findings) | Implemented and verified | Automated tests; Rule-based findings, no forecasting |
| F-66 | Executive overview (cross-module figures, rule-based risks) | Implemented and verified | Live run and tests |
| F-67 | Executive briefings (hashed fact snapshot, unverified-number check) | Implemented and verified | Automated tests; Flags, doesn't block, unverified numbers |
| F-68 | Insights (shared helpers) | Implemented and verified | Automated tests |
| F-69 | Research page | Partially implemented | Placeholder page; research runs as tasks |

## Integrations

Table: Feature status — integrations

| ID | Feature | Status | Basis or limitation |
| --- | --- | --- | --- |
| F-70 | OAuth framework (single-use state, PKCE, encrypted tokens, refresh, revoke on disconnect) | Implemented and verified | Automated tests; Needs the operator's OAuth apps |
| F-71 | Google Workspace: Gmail search/read/send, Calendar list/create | Requires external credentials or configuration | Never connected to a real Google account here |
| F-72 | Microsoft 365: Outlook mail search/read/send, calendar list/create | Requires external credentials or configuration | Never connected to a real Microsoft account here |
| F-73 | Slack: list/read channels, post | Requires external credentials or configuration | Never connected to a real Slack workspace here |
| F-74 | HubSpot import (contacts, deals; add and fill only) | Requires external credentials or configuration | One-way import |
| F-75 | QuickBooks Online import into the ledger | Requires external credentials or configuration | One-way import |
| F-76 | Scheduled imports (6 h to 7 days) | Requires external credentials or configuration | — |
| F-77 | Signed outbound webhooks (HMAC, SSRF guard) | Implemented and verified | Automated tests |
| F-78 | WhatsApp Business | Planned | Not built |
| F-79 | Xero, bank feeds, two-way CRM/accounting sync | Planned | Not built |
| F-80 | Connected Apps and marketplace pages | Requires external credentials or configuration | — |

## Administration and operations

Table: Feature status — administration and operations

| ID | Feature | Status | Basis or limitation |
| --- | --- | --- | --- |
| F-81 | Plans (Free, Team, Business) with enforced limits | Implemented and verified | Automated tests; No self-serve plan change |
| F-82 | Plan changes by operator command | Implemented and verified | Automated tests |
| F-83 | Billing (payment provider, self-serve) | Planned | Planned |
| F-84 | Industry packs (4 packs) | Implemented and verified | Automated tests; Four packs |
| F-85 | Credential re-encryption and key rotation | Implemented and verified | Automated tests; Keys from environment, no KMS |
| F-86 | Backups, restore, restore drill | Implemented and verified | Automated tests; Scheduling and off-host copies are the operator's job |
| F-87 | Health and readiness | Implemented and verified | Automated tests |
| F-88 | Organization settings page | Implemented and verified | Automated tests |
| F-89 | Envelope encryption with a KMS | Planned | Planned |
| F-90 | User preferences (theme, password, devices, 2FA) | Partially implemented | No notification preferences |

## Infrastructure and delivery

Table: Feature status — infrastructure and delivery

| ID | Feature | Status | Basis or limitation |
| --- | --- | --- | --- |
| F-91 | Local stack (PostgreSQL+pgvector, Redis, Mailpit) | Implemented and verified | Live run and tests |
| F-92 | Dockerfiles for API and web | Implemented but not independently verified | Image builds not run in this audit |
| F-93 | CI (GitHub Actions) | Implemented but not independently verified | CI results on GitHub not inspected |
| F-94 | Same-origin API proxy | Implemented and verified | Live run and tests |
| F-95 | Production deployment (Vercel + cloud) | Planned | Never deployed; no infrastructure-as-code |
| F-96 | `infrastructure/deployment`, `infrastructure/docker` | Not implemented | Removed on 2026-12-08 (D-15) |
| F-97 | `services/agent-runtime`, `services/workers`, `packages/agent-contracts` | Not implemented | README-only placeholders |
| F-98 | Dependency audits, load test, penetration test | Partially implemented | Not run |
