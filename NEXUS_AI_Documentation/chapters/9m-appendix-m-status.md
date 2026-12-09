# Appendix M — Implementation Status Matrix

This matrix lists all 98 features of the implementation audit (`research/IMPLEMENTATION_AUDIT.md`) with their classification and the evidence behind it. Chapter 39 discusses the matrix; the workbook `NEXUS_AI_Feature_and_Implementation_Matrix.xlsx` contains the same data with filters.

Table: Feature counts by classification

| Classification | Features |
| --- | --- |
| Implemented and verified | 71 |
| Implemented but not independently verified | 2 |
| Partially implemented | 5 |
| Requires external credentials or configuration | 10 |
| Planned | 8 |
| Not implemented | 2 |
| **Total** | **98** |

## Identity and tenancy

Table: Implementation status — Identity and tenancy

| ID | Feature | Status | Evidence |
| --- | --- | --- | --- |
| F-01 | Registration and sign-in (argon2id) | Implemented and verified (live run on 2026-12-08 and automated tests) | `apps/api/app/services/auth.py` (`AuthService.register`, `login`), `apps/api/app/core/security.py` (`hash_password`, `verify_password`, `burn_password_check`); tests: `integration/test_auth.py`, `unit/test_security.py` |
| F-02 | JWT access tokens + rotating refresh tokens with reuse detection | Implemented and verified (automated tests) | `core/security.py` (`create_access_token`, `decode_access_token`, key ids for rotation), `services/auth.py` `refresh` (reuse → session revoked, audited); tests: `integration/test_auth.py::test_refresh_rotates_and_detects_reuse`, `unit/test_security.py` |
| F-03 | HttpOnly auth cookies | Implemented and verified (automated tests) | `apps/api/app/core/cookies.py`; tests: `integration/test_auth.py` |
| F-04 | Email verification and password reset/change | Implemented and verified (live run on 2026-12-08 and automated tests) | `services/auth.py` (`_issue_link`, `_consume_link`, `forgot_password`, `reset_password`), `apps/api/app/core/mailer.py` (SMTP). Live: a reset email arrived in Mailpit; tests: `integration/test_account.py` |
| F-05 | Two-factor sign-in (TOTP + recovery codes) | Implemented and verified (automated tests) | `apps/api/app/core/totp.py`, `services/auth.py` (`start_mfa_setup`, `enable_mfa`, `complete_mfa_login`); UI `apps/web/src/components/auth/two-factor-settings.tsx`; tests: `integration/test_mfa.py`, `unit/test_totp.py` |
| F-06 | Organization-enforced two-factor | Implemented and verified (automated tests) | `organizations.settings` (JSONB) policy; `routes/organizations.py` `update_settings`; UI `components/auth/two-factor-required-banner.tsx`; tests: `integration/test_mfa.py::test_organizations_can_require_two_factor`, web `two-factor-required.test.tsx` |
| F-07 | Signed-in devices (list, revoke, revoke others) | Implemented and verified (automated tests) | `services/auth.py` (`list_sessions`, `revoke_session`, `revoke_other_sessions`); UI `components/auth/signed-in-devices.tsx`; tests: `integration/test_admin_tools.py::test_people_see_and_sign_out_their_own_devices` |
| F-08 | Organizations and onboarding | Implemented and verified (live run on 2026-12-08 and automated tests) | `services/organizations.py`; UI `/onboarding` (`components/onboarding/create-organization-form.tsx`); tests: `integration/test_tenancy.py` |
| F-09 | Roles (owner, admin, member, viewer) | Implemented and verified (automated tests) | `apps/api/app/api/deps.py` `require_role`; enum `membership_role`; UI `/settings/roles` (`components/modules/roles-matrix.tsx`); tests: `integration/test_tenancy.py`, `integration/test_team.py` |
| F-10 | Invitations, role changes, removal, owner protection | Implemented and verified (automated tests) | `services/team.py`, `routes/team.py`; UI `/settings/members`, `/invite/[token]`; tests: `integration/test_team.py` |
| F-11 | PostgreSQL row-level security (tenant isolation) | Implemented and verified (automated tests) | `apps/api/app/db/session.py` (`tenant_session`: `SET LOCAL ROLE nexus_app`, `app.user_id`/`app.org_id`); 112 policies on 35 tables (migrations 0002–0020); tests: `integration/test_tenancy.py` (16 tests) |
| F-12 | SSO (SAML/OIDC), advanced RBAC | Planned (roadmap or in-app 'planned' label) | Roadmap Phase 5 "Planned" |

## AI layer and agents

Table: Implementation status — AI layer and agents

| ID | Feature | Status | Evidence |
| --- | --- | --- | --- |
| F-13 | Provider router (Claude and Gemini) | Implemented and verified (live run on 2026-12-08 and automated tests) | `apps/api/app/ai/router.py` (`ProviderRouter`, `build_model_provider`); each model's `provider` in `ai/catalog.py` picks the provider. Live: both keys passed `/ai/provider/check`; tests: `unit/test_gemini_provider.py`, `unit/test_ai_provider.py` |
| F-14 | Anthropic Claude provider | Requires external credentials or configuration (tested against mocked provider HTTP) | `ai/anthropic_provider.py` (effort, refusal fallback, server tools, billing/auth/rate-limit error mapping). Live: key accepted, runs fail with "credit balance" because the account has no credits; tests: `unit/test_ai_provider.py` |
| F-15 | Google Gemini provider (OpenAI-compatible endpoint) | Implemented and verified (live run on 2026-12-08 and automated tests) | `ai/openai_compat_provider.py` (`GeminiProvider`, schema sanitising, thought-signature round trip, overload retry). Live: tasks and a workflow ran on `gemini-3.6-flash`; tests: `unit/test_gemini_provider.py` (14) |
| F-16 | Model catalog (4 Claude, 3 Gemini models) | Implemented and verified (live run on 2026-12-08 and automated tests) | `ai/catalog.py` (`MODELS`, `fit_to_providers`); tests: `unit/test_agents_and_tools.py` |
| F-17 | Versioned agent registry (immutable versions) | Implemented and verified (live run on 2026-12-08 and automated tests) | `apps/api/app/agents/service.py`, `schemas/agents.py` (`AgentConfig` validation). Live: Research and Sales agents moved to versions 2–4; tests: `integration/test_agents.py` |
| F-18 | 10 agent templates | Implemented and verified (live run on 2026-12-08 and automated tests) | `apps/api/app/agents/templates.py` (Supervisor, Research, Sales, Customer Success, Marketing, Finance, Operations, Executive, Knowledge, Compliance). Detail: [04-agents-integrations-workflows.md](04-agents-integrations-workflows.md); tests: `integration/test_agents.py` |
| F-19 | Agent Studio (edit, version history, test run) | Implemented and verified (automated tests) | UI `/agents/[agentId]` (`components/agents/agent-studio.tsx`, `agent-test-panel.tsx`); `routes/agents.py` `test_agent` (one real model call, no tools, rate-limited); tests: `integration/test_agents.py`, web `agents.test.tsx` |
| F-20 | Tool framework and registry (38 tools) | Implemented and verified (live run on 2026-12-08 and automated tests) | `apps/api/app/tools/registry.py` (`ToolSpec`, `ToolContext`), `tools/builtin.py`. Live: `crm.search_contacts`, `executive.overview` and others called by Gemini agents; tests: `unit/test_agents_and_tools.py`, `integration/test_runtime.py` |
| F-21 | Supervisor delegation (depth 0 only) | Implemented and verified (automated tests) | `apps/api/app/runtime/engine.py` (`DELEGATE_TOOL`, `_delegate`; only a Supervisor at depth 0 may delegate); tests: `integration/test_runtime.py::test_supervisor_delegates_to_specialist` |
| F-22 | Prompt-injection boundary | Implemented and verified (automated tests) | `apps/api/app/ai/prompts.py` (`build_system_prompt`: tool output and inbound content treated as data); `runtime/inbound.py`, `runtime/workflows.py` wrap external text; tests: `unit/test_agents_and_tools.py::test_system_prompt_puts_platform_rules_before_org_instructions`, `integration/test_inbound_triggers.py` |
| F-23 | Server-side web search/fetch | Requires external credentials or configuration (tested against mocked provider HTTP) | Anthropic server tools `web.search`, `web.fetch` (`tools/builtin.py`); rejected for non-Claude models by `AgentConfig` validator; tests: `unit/test_gemini_provider.py::test_claude_only_tools_are_refused_for_gemini_agents` |
| F-24 | Token usage and estimated cost | Implemented and verified (automated tests) | `usage_records`; UI `/settings/billing` (`components/insights/usage-view.tsx`). Gemini models are priced at 0 (free tier); tests: `integration/test_team.py`, `integration/test_plans.py`, `integration/test_agents.py` |
| F-25 | Long-term agent memory | Partially implemented (see limitations) | Only conversation continuation: `follow_up_of` links tasks into a conversation (`services/tasks.py`). No cross-task memory store; tests: `integration/test_runtime.py::test_follow_up_carries_conversation_history` |

## Task runtime and worker

Table: Implementation status — Task runtime and worker

| ID | Feature | Status | Evidence |
| --- | --- | --- | --- |
| F-26 | Task submission (per-org hourly limit) | Implemented and verified (live run on 2026-12-08 and automated tests) | `services/tasks.py`, `routes/tasks.py`; `TASKS_PER_HOUR` (default 60). Live: three tasks submitted; tests: `integration/test_runtime.py` |
| F-27 | Durable worker with leases | Implemented and verified (live run on 2026-12-08 and automated tests) | `apps/api/app/worker.py` (`claim` with `UPDATE … FOR UPDATE SKIP LOCKED … RETURNING`, `reap_expired_leases`; lease 120 s, concurrency 2). Live: worker ran every task; tests: `integration/test_runtime.py` |
| F-28 | Policy-checked agent loop with limits | Implemented and verified (live run on 2026-12-08 and automated tests) | `runtime/engine.py` (`_loop`, max steps, token budget, timeout, 20,000-char tool-result cap), `runtime/executor.py` (runs as the task's creator in a tenant session); tests: `integration/test_runtime.py::test_step_limit_stops_runaway_agents` |
| F-29 | Run events and live timeline | Implemented and verified (automated tests) | `runtime/recorder.py`; UI `/command-center` (`components/tasks/command-center.tsx`); tests: `integration/test_runtime.py`, web `tasks.test.tsx` |
| F-30 | Cancel and retry | Implemented and verified (automated tests) | `routes/tasks.py` `cancel_task`, `retry_task` (retry creates a new task); tests: `integration/test_runtime.py` |
| F-31 | Tasks page and conversations | Implemented and verified (automated tests) | UI `/tasks` (`components/tasks/tasks-view.tsx`); tests: web `tasks.test.tsx` |
| F-32 | Honest "no provider" behaviour | Implemented and verified (automated tests) | `ai/provider.py` `NO_PROVIDER_MESSAGE`; 503 `provider_not_configured`; tests: `integration/test_agents.py` |
| F-33 | Agent Activity page | Implemented and verified (automated tests) | UI `/activity` (`components/insights/activity-view.tsx`); tests: `integration/test_team.py::test_activity_and_usage_reflect_recorded_runs` |

## Governance and approvals

Table: Implementation status — Governance and approvals

| ID | Feature | Status | Evidence |
| --- | --- | --- | --- |
| F-34 | Action levels and policy engine | Implemented and verified (live run on 2026-12-08 and automated tests) | `apps/api/app/tools/policy.py` (`evaluate_tool_call`): L0 allow, L1 approval unless `auto_execute_level_1`, L2 always approval, off-allowlist denied. Live: `drafts.create` (L1) went to approval; tests: `unit/test_governance.py`, `integration/test_runtime.py::test_tool_outside_allowlist_is_denied` |
| F-35 | Approval gateway with payload hash | Implemented and verified (live run on 2026-12-08 and automated tests) | `services/approvals.py` (`payload_hash` = SHA-256 of canonical JSON, `approve_and_execute` requires the reviewed hash). Live: a pending approval with stored hash; tests: `integration/test_approvals.py` (incl. `test_database_forbids_payload_edits_even_for_admins`) |
| F-36 | Approval expiry (1–168 h, default 24 h) | Implemented and verified (automated tests) | `runtime/recorder.py` (`expires_at`), `schemas/organizations.py` `approval_ttl_hours`; `services/approvals.py` `_effective_status`; tests: `integration/test_approvals.py` |
| F-37 | Idempotent execution of approved actions | Implemented and verified (automated tests) | `ToolContext.idempotency_key`; webhooks send it (`integrations/webhooks.py` `deliver`); tests: `integration/test_approvals.py::test_approving_exact_payload_executes_once_with_signature`, `integration/test_microsoft.py::test_send_is_idempotent_per_approval` |
| F-38 | Approvals inbox | Implemented and verified (automated tests) | UI `/approvals` (`components/approvals/approvals-view.tsx`, `approval-card.tsx`); tests: web `approval-card.test.tsx` |
| F-39 | Organization action policy (Level 1 auto-run, TTL) | Implemented and verified (automated tests) | `routes/organizations.py` `update_settings`; UI `components/modules/action-policy-card.tsx`; tests: `unit/test_governance.py` |
| F-40 | Audit log and CSV export | Implemented and verified (automated tests) | `services/audit.py`, `services/audit_logs.py`; UI `/audit-logs`; tests: `integration/test_admin_tools.py` |
| F-41 | Internal drafts | Implemented and verified (automated tests) | `tools/builtin.py` `drafts.create` (L1); `routes/integrations.py` drafts routes; tests: `integration/test_crm_knowledge.py::test_agent_writes_need_approval_and_are_marked` (no test calls the `/drafts` routes directly) |

## Workflows

Table: Implementation status — Workflows

| ID | Feature | Status | Evidence |
| --- | --- | --- | --- |
| F-42 | Multi-step workflows (≤ 10 steps) with conditions | Implemented and verified (live run on 2026-12-08 and automated tests) | `services/workflows.py`, `runtime/workflows.py`; conditions `always`, `previous_contains`, `previous_not_contains` (`schemas/workflows.py`). Live: "Hot lead follow-up" ran 2 steps; tests: `integration/test_workflows.py` |
| F-43 | Manual trigger | Implemented and verified (live run on 2026-12-08 and automated tests) | `routes/workflows.py` `start_run`. Live; tests: `integration/test_workflows.py` |
| F-44 | Schedule trigger (every 15 min to 7 days) | Implemented and verified (automated tests) | `runtime/workflows.py` `start_due_schedules`; tests: `integration/test_workflows.py` |
| F-45 | Webhook trigger (secret URL, 16 KB, rate-limited) | Implemented and verified (automated tests) | `routes/workflows.py` `workflow_hook`, `rotate_hook`; tests: `integration/test_workflows.py::test_event_webhook` |
| F-46 | Inbound email (Gmail, Outlook) and Slack triggers (polled every 120 s) | Requires external credentials or configuration (tested against mocked provider HTTP) | `apps/api/app/runtime/inbound.py`; tests: `integration/test_inbound_triggers.py` |
| F-47 | Visual workflow builder | Partially implemented (see limitations) | Form-based builder in `components/workflows/workflows-view.tsx` (ordered steps); no drag-and-drop canvas; tests: web `workflows.test.tsx` |

## Business modules

Table: Implementation status — Business modules

| ID | Feature | Status | Evidence |
| --- | --- | --- | --- |
| F-48 | Dashboard (overview) | Implemented and verified (live run on 2026-12-08 and automated tests) | UI `/` (`components/dashboard/*`: platform status, setup checklist, task composer, counts). Live; tests: web `platform-status.test.tsx` |
| F-49 | AI Command Center | Implemented and verified (automated tests) | UI `/command-center` (`components/tasks/command-center.tsx`); tests: web `tasks.test.tsx` |
| F-50 | CRM contacts and append-only interactions | Implemented and verified (live run on 2026-12-08 and automated tests) | `services/crm.py`; tools in `tools/business.py`. Live: agent answer matched `contacts`; tests: `integration/test_crm_knowledge.py` |
| F-51 | Deals and pipeline (exact per-currency totals) | Implemented and verified (live run on 2026-12-08 and automated tests) | `services/crm.py`; `crm.pipeline_summary` tool. Live: won deal $1,234.50 matched; tests: `integration/test_crm_knowledge.py` |
| F-52 | Follow-ups | Implemented and verified (automated tests) | `services/crm.py`; tools `crm.follow_ups`, `crm.set_follow_up`; tests: `integration/test_crm_knowledge.py` |
| F-53 | Referrals (BNI-style) and partner summary | Implemented and verified (automated tests) | `services/crm.py`; tool `crm.referral_summary`; tests: `integration/test_crm_knowledge.py` |
| F-54 | Sales and Customer Intelligence pages | Implemented and verified (automated tests) | UI `/intelligence/sales` (`components/crm/sales-view.tsx`), `/intelligence/customers` (`components/crm/customers-view.tsx`); tests: web `crm.test.tsx` |
| F-55 | Knowledge base: text, PDF and DOCX uploads, sections | Implemented and verified (automated tests) | `services/knowledge.py`, `services/pdf_text.py` (pypdf, no OCR), `services/docx_text.py`; UI `/knowledge/documents`; tests: `integration/test_crm_knowledge.py`, `unit/test_pdf_text.py`, `unit/test_docx_text.py`, `unit/test_knowledge_text.py` |
| F-56 | Keyword search with citations | Implemented and verified (automated tests) | PostgreSQL full-text search on `knowledge_chunks.search_vector` (tsvector); tool `knowledge.search`; UI `/knowledge`; tests: `integration/test_crm_knowledge.py`, web `knowledge.test.tsx` |
| F-57 | Semantic (vector) search | Planned (roadmap or in-app 'planned' label) | `vector` extension installed (migration 0001) but **no vector column or embeddings code exists**. Roadmap: "Planned (needs an embeddings provider)" |
| F-58 | Finance ledger with admin voids | Implemented and verified (live run on 2026-12-08 and automated tests) | `services/finance.py`, `apps/api/app/core/money.py` (integer minor units). Live: income $860.88 (2 transactions) matched; tests: `integration/test_finance.py`, `unit/test_finance_calc.py` |
| F-59 | CSV import with preview | Implemented and verified (automated tests) | `services/imports.py`; tests: `integration/test_finance.py` (CSV preview, commit, duplicates, all-or-nothing) |
| F-60 | Budgets, receivables, invoices with exact tax | Implemented and verified (automated tests) | `services/finance.py`; tools `finance.budget_status`, `finance.receivables`; tests: `integration/test_finance.py` |
| F-61 | Multi-currency with recorded exchange rates | Implemented and verified (automated tests) | `apps/api/app/core/fx.py`; no live rate feed; tests: `integration/test_exchange_rates.py`, `unit/test_fx.py` |
| F-62 | Finance Intelligence page | Implemented and verified (automated tests) | UI `/intelligence/finance` (`components/finance/finance-view.tsx`); tests: web `finance.test.tsx` (13) |
| F-63 | Marketing campaigns, content, hash-bound review, calendar, recorded results | Implemented and verified (automated tests) | `services/marketing.py` (`content_hash`); UI `/intelligence/marketing`; tests: `integration/test_marketing.py`, `unit/test_marketing_calc.py`, web `marketing.test.tsx` |
| F-64 | Publishing to social/email platforms, channel analytics import | Planned (roadmap or in-app 'planned' label) | Roadmap Phase 3/4 "Planned". `POST /marketing/content/{id}/published` only **records** that something was published |
| F-65 | Operations Intelligence (health, backlog, rule-based findings) | Implemented and verified (automated tests) | `services/operations.py`; tools `operations.overview`, `operations.recent_failures`; UI `/intelligence/operations`; tests: `integration/test_operations.py`, `unit/test_operations_rules.py` |
| F-66 | Executive overview (cross-module figures, rule-based risks) | Implemented and verified (live run on 2026-12-08 and automated tests) | `services/executive.py`; tool `executive.overview`. Live: the Research Agent used it and figures matched the database; tests: `integration/test_executive.py`, `unit/test_executive_rules.py` |
| F-67 | Executive briefings (hashed fact snapshot, unverified-number check) | Implemented and verified (automated tests) | `services/executive.py` (`unverified_numbers`); UI `/intelligence/executive`; tests: `integration/test_executive.py` |
| F-68 | Insights (shared helpers) | Implemented and verified (automated tests) | `services/insights.py`; tests: covered via module tests |
| F-69 | Research page | Partially implemented (see limitations) | `/research` renders `ModulePage` with "Planned · Phase 3" (fixed from Phase 1, D-09) (`components/modules/module-page.tsx`). Research itself works through the Research Agent as a task; tests: web `module-page.test.tsx` |

## Integrations

Table: Implementation status — Integrations

| ID | Feature | Status | Evidence |
| --- | --- | --- | --- |
| F-70 | OAuth framework (single-use state, PKCE, encrypted tokens, refresh, revoke on disconnect) | Implemented and verified (automated tests) | `apps/api/app/integrations/oauth.py` (`PROVIDERS`), `routes/connections.py`, `core/crypto.py` (MultiFernet); tests: `integration/test_connections.py` |
| F-71 | Google Workspace: Gmail search/read/send, Calendar list/create | Requires external credentials or configuration (tested against mocked provider HTTP) | `tools/google.py`; scopes `gmail.readonly`, `gmail.send`, `calendar.events`; tests: `integration/test_connections.py`, `unit/test_google_text.py` |
| F-72 | Microsoft 365: Outlook mail search/read/send, calendar list/create | Requires external credentials or configuration (tested against mocked provider HTTP) | `tools/microsoft.py`; scopes `Mail.Read`, `Mail.Send`, `Calendars.ReadWrite`; tests: `integration/test_microsoft.py` |
| F-73 | Slack: list/read channels, post | Requires external credentials or configuration (tested against mocked provider HTTP) | `tools/slack.py`; tests: `integration/test_connections.py` |
| F-74 | HubSpot import (contacts, deals; add and fill only) | Requires external credentials or configuration (tested against mocked provider HTTP) | `services/integrations.py`, `routes/connections.py` `sync_hubspot`; tests: `integration/test_imports.py` |
| F-75 | QuickBooks Online import into the ledger | Requires external credentials or configuration (tested against mocked provider HTTP) | `routes/connections.py` `sync_quickbooks`; tests: `integration/test_imports.py` |
| F-76 | Scheduled imports (6 h to 7 days) | Requires external credentials or configuration (tested against mocked provider HTTP) | `services/sync_schedules.py`; tests: `integration/test_sync_schedules.py` |
| F-77 | Signed outbound webhooks (HMAC, SSRF guard) | Implemented and verified (automated tests) | `apps/api/app/integrations/webhooks.py` (`sign`, `verify`, `ensure_public_target`); tool `webhook.send` (L2); tests: `integration/test_approvals.py::test_webhook_management`, `unit/test_governance.py` (SSRF, URL rules) |
| F-78 | WhatsApp Business | Planned (roadmap or in-app 'planned' label) | Listed in `integrations/catalog.py` with status "planned"; no connector |
| F-79 | Xero, bank feeds, two-way CRM/accounting sync | Planned (roadmap or in-app 'planned' label) | Roadmap "Planned"; no code |
| F-80 | Connected Apps and marketplace pages | Requires external credentials or configuration (tested against mocked provider HTTP) | UI `/integrations`, `/integrations/marketplace` (`components/integrations/integrations-view.tsx`); status reported honestly (`not_configured`, `available`, `error`, `planned`); tests: web `oauth-connections.test.tsx` |

## Administration and operations

Table: Implementation status — Administration and operations

| ID | Feature | Status | Evidence |
| --- | --- | --- | --- |
| F-81 | Plans (Free, Team, Business) with enforced limits | Implemented and verified (automated tests) | `apps/api/app/core/plans.py`, `services/plans.py`; UI `components/modules/plan-usage-card.tsx`; tests: `integration/test_plans.py` |
| F-82 | Plan changes by operator command | Implemented and verified (automated tests) | `apps/api/app/cli.py` `set-plan`; tests: `integration/test_plans.py::test_only_an_operator_changes_the_plan` |
| F-83 | Billing (payment provider, self-serve) | Planned (roadmap or in-app 'planned' label) | Roadmap "Planned". `/settings/billing` ("Plan & Usage") shows the plan, limits and usage |
| F-84 | Industry packs (4 packs) | Implemented and verified (automated tests) | `apps/api/app/services/industry.py`, `apps/api/app/agents/industry.py`: professional services, e-commerce, SaaS, real estate; tests: `integration/test_industry_packs.py`, `unit/test_industry_packs.py` |
| F-85 | Credential re-encryption and key rotation | Implemented and verified (automated tests) | `cli.py` `rotate-credentials`; `core/crypto.py` `rotate`; JWT key ids in `core/security.py`; tests: `integration/test_admin_tools.py`, `integration/test_hardening.py` |
| F-86 | Backups, restore, restore drill | Implemented and verified (automated tests) | `scripts/backup.sh`, `scripts/restore.sh`, `scripts/backup-drill.sh`, `docs/operations/backup-and-restore.md`. Last drill 2026-12-08: 4 of 4 checks, 40 tables; tests: the drill script itself |
| F-87 | Health and readiness | Implemented and verified (automated tests) | `routes/health.py`, `services/health.py` (PostgreSQL, pgvector, Redis); tests: `unit/test_health.py`, `integration/test_infrastructure.py` |
| F-88 | Organization settings page | Implemented and verified (automated tests) | UI `/settings/organization`; tests: web `org-views.test.tsx` |
| F-89 | Envelope encryption with a KMS | Planned (roadmap or in-app 'planned' label) | Roadmap "Planned"; keys come from environment variables |
| F-90 | User preferences (theme, password, devices, 2FA) | Partially implemented (see limitations) | UI `/preferences`; no notification preferences; tests: web `theme-selector.test.tsx` |

## Infrastructure and delivery

Table: Implementation status — Infrastructure and delivery

| ID | Feature | Status | Evidence |
| --- | --- | --- | --- |
| F-91 | Local stack (PostgreSQL+pgvector, Redis, Mailpit) | Implemented and verified (live run on 2026-12-08 and automated tests) | `docker-compose.yml`; containers healthy on 2026-12-08 |
| F-92 | Dockerfiles for API and web | Implemented but not independently verified (files present; not executed in this audit) | `apps/api/Dockerfile`, `apps/web/Dockerfile`; compose `app` profile. Image builds not run in this audit |
| F-93 | CI (GitHub Actions) | Implemented but not independently verified (files present; not executed in this audit) | `.github/workflows/ci.yml`: format, lint, typecheck, tests, build, Alembic upgrade, API integration tests. CI run results not inspected in this audit |
| F-94 | Same-origin API proxy | Implemented and verified (live run on 2026-12-08 and automated tests) | `apps/web/src/app/api/v1/[...path]/route.ts`; the web app holds no secrets |
| F-95 | Production deployment (Vercel + cloud) | Planned (roadmap or in-app 'planned' label) | `infrastructure/README.md` says "Target hosting (planned)". No `vercel.json`, no infrastructure-as-code |
| F-96 | `infrastructure/deployment`, `infrastructure/docker` | Not implemented (empty folders removed on 2026-12-08 (D-15)) | Empty, untracked folders |
| F-97 | `services/agent-runtime`, `services/workers`, `packages/agent-contracts` | Not implemented (placeholder only) | README-only placeholders; the runtime and worker live in `apps/api` (the README says so) |
| F-98 | Dependency audits, load test, penetration test | Partially implemented (see limitations) | Not run (stated in `CHECKLIST.md` §1) |
