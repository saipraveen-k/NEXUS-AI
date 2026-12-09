# NEXUS AI implementation audit

**Verification dates:** audit performed on 2026-12-08 against the local workspace
`C:/tempp/projects/NEXUS AI`; re-checked on 2026-12-09 (164 API routes with unchanged access levels,
341 API tests collected, migration head `0020`). Only the local code was used: no remote repository
was read.

**Evidence rules.** Every row cites local files, functions, tables, routes or tests. Paths are relative
to the repository root; API handlers are in `apps/api/app/api/v1/routes/<module>.py`, and `core/`,
`services/`, `tools/`, `runtime/`, `ai/` mean `apps/api/app/<dir>`. Web components are under
`apps/web/src/components/`. The complete route, table, tool, page and test catalogs are generated from
the code in `sources/audit/` (02–07).

**Test results used here** (run on 2026-12-08, all passing): API 341 (173 unit, 168 integration,
against real PostgreSQL 17 and Redis 8), web 152, shared types 43. Live runs used Google Gemini
(`gemini-3.6-flash`); the Anthropic key was valid but the account had no credits, so no Claude run
was possible.

**Application changes after the audit.** On 2026-12-08 the documentation discrepancies D-01–D-15 were
fixed at the owner's request (documentation, labels, one docstring, one UI hint; no behaviour change).
See `sources/audit/08-discrepancies.md`.

## Classification

| Classification | Meaning |
| --- | --- |
| Implemented and verified | Code present **and** exercised: by automated tests and/or a live run (the basis is given per feature) |
| Implemented but not independently verified | Code present; not executed during this audit |
| Partially implemented | Part of the described capability exists; the gap is in Limitations |
| Requires external credentials or configuration | Code present and tested with mocked provider HTTP; a real run needs OAuth apps or keys this environment lacks |
| Planned | Not implemented; listed as planned in the roadmap or the app |
| Not implemented | Placeholder or absent |
| Proposed future enhancement | Suggested by this documentation (none are classified as features here; see the roadmap chapter) |

## Summary (98 features)

| Classification | Features |
| --- | --- |
| Implemented and verified | 71 |
| Implemented but not independently verified | 2 |
| Partially implemented | 5 |
| Requires external credentials or configuration | 10 |
| Planned | 8 |
| Not implemented | 2 |
| Proposed future enhancement | 0 |

## Identity and tenancy

### F-01 Registration and sign-in (argon2id)

| Field | Evidence |
| --- | --- |
| Purpose | Create an account and sign in with email and password |
| Frontend | `/sign-up`, `/sign-in` (`components/auth/sign-up-form.tsx`, `sign-in-form.tsx`) |
| Backend | `apps/api/app/services/auth.py` (`AuthService.register`, `login`), `apps/api/app/core/security.py` (`hash_password`, `verify_password`, `burn_password_check`) |
| Database | `users`, `auth_sessions` |
| APIs | `POST /auth/register`, `/auth/login` |
| Agents | — |
| Tools | — |
| Security | argon2id hashing; equal-time check for unknown emails; sign-in rate limits (S-01, S-02, S-08) |
| Tests | `integration/test_auth.py`, `unit/test_security.py` |
| Status | **Implemented and verified** (live run on 2026-12-08 and automated tests) |
| Limitations | No SSO; no social sign-in |

### F-02 JWT access tokens + rotating refresh tokens with reuse detection

| Field | Evidence |
| --- | --- |
| Purpose | Keep people signed in safely with short-lived tokens |
| Frontend | `src/proxy.ts` refreshes expired access tokens |
| Backend | `core/security.py` (`create_access_token`, `decode_access_token`, key ids for rotation), `services/auth.py` `refresh` (reuse → session revoked, audited) |
| Database | `auth_sessions`, `auth_refresh_tokens` |
| APIs | `POST /auth/refresh`, `/auth/logout` |
| Agents | — |
| Tools | — |
| Security | 900 s JWTs with key ids; refresh tokens stored as hashes, rotated, reuse revokes the session (S-03, S-04) |
| Tests | `integration/test_auth.py::test_refresh_rotates_and_detects_reuse`, `unit/test_security.py` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | — |

### F-03 HttpOnly auth cookies

| Field | Evidence |
| --- | --- |
| Purpose | Carry the session without exposing tokens to scripts |
| Frontend | Same-origin proxy forwards cookies |
| Backend | `apps/api/app/core/cookies.py` |
| Database | — |
| APIs | set by sign-in routes |
| Agents | — |
| Tools | — |
| Security | HttpOnly, Secure outside dev/test; Origin check on cookie writes (S-05, S-06) |
| Tests | `integration/test_auth.py` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | — |

### F-04 Email verification and password reset/change

| Field | Evidence |
| --- | --- |
| Purpose | Confirm email ownership and recover access |
| Frontend | `/verify-email`, `/forgot-password`, `/reset-password` |
| Backend | `services/auth.py` (`_issue_link`, `_consume_link`, `forgot_password`, `reset_password`), `apps/api/app/core/mailer.py` (SMTP). Live: a reset email arrived in Mailpit |
| Database | `user_tokens` |
| APIs | `/auth/verify-email*`, `/auth/password/*` |
| Agents | — |
| Tools | — |
| Security | Single-use hashed expiring links (S-09) |
| Tests | `integration/test_account.py` |
| Status | **Implemented and verified** (live run on 2026-12-08 and automated tests) |
| Limitations | Needs an SMTP server (Mailpit locally) |

### F-05 Two-factor sign-in (TOTP + recovery codes)

| Field | Evidence |
| --- | --- |
| Purpose | Second factor at sign-in |
| Frontend | `/preferences` (two-factor settings component) |
| Backend | `apps/api/app/core/totp.py`, `services/auth.py` (`start_mfa_setup`, `enable_mfa`, `complete_mfa_login`); UI `apps/web/src/components/auth/two-factor-settings.tsx` |
| Database | `user_mfa` |
| APIs | `/auth/mfa/*`, `/auth/login/mfa` |
| Agents | — |
| Tools | — |
| Security | RFC 6238 TOTP, replay block via `last_step`, hashed recovery codes (S-10) |
| Tests | `integration/test_mfa.py`, `unit/test_totp.py` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | No WebAuthn/passkeys |

### F-06 Organization-enforced two-factor

| Field | Evidence |
| --- | --- |
| Purpose | Let an organization require two-factor for all members |
| Frontend | `components/auth/two-factor-required-banner.tsx`, organization settings page |
| Backend | `organizations.settings` (JSONB) policy; `routes/organizations.py` `update_settings`; UI `components/auth/two-factor-required-banner.tsx` |
| Database | `organizations` |
| APIs | `PATCH /organizations/{id}/settings` |
| Agents | — |
| Tools | — |
| Security | Members without two-factor get 403 `two_factor_required`; admin must enable own 2FA first |
| Tests | `integration/test_mfa.py::test_organizations_can_require_two_factor`, web `two-factor-required.test.tsx` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | — |

### F-07 Signed-in devices (list, revoke, revoke others)

| Field | Evidence |
| --- | --- |
| Purpose | See and revoke signed-in devices |
| Frontend | `components/auth/signed-in-devices.tsx` on `/preferences` |
| Backend | `services/auth.py` (`list_sessions`, `revoke_session`, `revoke_other_sessions`); UI `components/auth/signed-in-devices.tsx` |
| Database | `auth_sessions` |
| APIs | `/auth/sessions*` |
| Agents | — |
| Tools | — |
| Security | Sessions can be revoked individually or all-but-current |
| Tests | `integration/test_admin_tools.py::test_people_see_and_sign_out_their_own_devices` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | — |

### F-08 Organizations and onboarding

| Field | Evidence |
| --- | --- |
| Purpose | Create a workspace for a business |
| Frontend | `/onboarding` (`create-organization-form.tsx`), organization switcher in the shell |
| Backend | `services/organizations.py`; UI `/onboarding` (`components/onboarding/create-organization-form.tsx`) |
| Database | `organizations`, `memberships` |
| APIs | `/organizations*` |
| Agents | — |
| Tools | `workspace.get_organization` |
| Security | Creator becomes owner; audited |
| Tests | `integration/test_tenancy.py` |
| Status | **Implemented and verified** (live run on 2026-12-08 and automated tests) |
| Limitations | — |

### F-09 Roles (owner, admin, member, viewer)

| Field | Evidence |
| --- | --- |
| Purpose | Limit what each member can do |
| Frontend | `/settings/roles` (`roles-matrix.tsx`) |
| Backend | `apps/api/app/api/deps.py` `require_role`; enum `membership_role`; UI `/settings/roles` (`components/modules/roles-matrix.tsx`) |
| Database | `memberships` |
| APIs | every org route |
| Agents | — |
| Tools | — |
| Security | `require_role` on 72 routes plus in-handler checks (S-11) |
| Tests | `integration/test_tenancy.py`, `integration/test_team.py` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | Fixed four roles; no custom roles |

### F-10 Invitations, role changes, removal, owner protection

| Field | Evidence |
| --- | --- |
| Purpose | Bring people into an organization |
| Frontend | `/settings/members`, `/invite/[token]` |
| Backend | `services/team.py`, `routes/team.py`; UI `/settings/members`, `/invite/[token]` |
| Database | `invitations`, `memberships` |
| APIs | `/organizations/{id}/invitations*`, `/invitations/*` |
| Agents | — |
| Tools | `workspace.list_members` |
| Security | Hashed invitation tokens; owners can't be removed or demoted by admins |
| Tests | `integration/test_team.py` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | — |

### F-11 PostgreSQL row-level security (tenant isolation)

| Field | Evidence |
| --- | --- |
| Purpose | Keep each organization's data invisible to others |
| Frontend | — |
| Backend | `apps/api/app/db/session.py` (`tenant_session`: `SET LOCAL ROLE nexus_app`, `app.user_id`/`app.org_id`); 112 policies on 35 tables (migrations 0002–0020) |
| Database | 35 tables |
| APIs | all tenant routes |
| Agents | All agents (runs execute in tenant sessions) |
| Tools | All tools |
| Security | `SET LOCAL ROLE nexus_app`; 112 policies; cross-tenant reads return 404 (S-12, S-13) |
| Tests | `integration/test_tenancy.py` (16 tests) |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | No `FORCE ROW LEVEL SECURITY`: isolation relies on the role switch; system sessions bypass RLS (S-14) |

### F-12 SSO (SAML/OIDC), advanced RBAC

| Field | Evidence |
| --- | --- |
| Purpose | Enterprise sign-in and fine-grained roles |
| Frontend | — |
| Backend | Roadmap Phase 5 "Planned" |
| Database | — |
| APIs | — |
| Agents | — |
| Tools | — |
| Security | — |
| Tests | — |
| Status | **Planned** (roadmap or in-app 'planned' label) |
| Limitations | Planned; not implemented |


## AI layer and agents

### F-13 Provider router (Claude and Gemini)

| Field | Evidence |
| --- | --- |
| Purpose | Send each model's requests to the right AI provider |
| Frontend | Model picker in Agent Studio (from `GET /ai/catalog`) |
| Backend | `apps/api/app/ai/router.py` (`ProviderRouter`, `build_model_provider`); each model's `provider` in `ai/catalog.py` picks the provider. Live: both keys passed `/ai/provider/check` |
| Database | — |
| APIs | `GET /ai/catalog`, `POST /ai/provider/check` |
| Agents | All agents |
| Tools | — |
| Security | Keys only in server env; safe error messages (S-29) |
| Tests | `unit/test_gemini_provider.py`, `unit/test_ai_provider.py` |
| Status | **Implemented and verified** (live run on 2026-12-08 and automated tests) |
| Limitations | No automatic fallback between providers; no cost-aware routing |

### F-14 Anthropic Claude provider

| Field | Evidence |
| --- | --- |
| Purpose | Run agents on Anthropic Claude |
| Frontend | — |
| Backend | `ai/anthropic_provider.py` (effort, refusal fallback, server tools, billing/auth/rate-limit error mapping). Live: key accepted, runs fail with "credit balance" because the account has no credits |
| Database | — |
| APIs | — |
| Agents | Any agent set to a Claude model |
| Tools | `web.search`, `web.fetch` (server tools) |
| Security | API key server-side only |
| Tests | `unit/test_ai_provider.py` |
| Status | **Requires external credentials or configuration** (tested against mocked provider HTTP) |
| Limitations | Key valid but the account had no credits on 2026-12-08, so no live Claude run |

### F-15 Google Gemini provider (OpenAI-compatible endpoint)

| Field | Evidence |
| --- | --- |
| Purpose | Run agents on Google Gemini |
| Frontend | — |
| Backend | `ai/openai_compat_provider.py` (`GeminiProvider`, schema sanitising, thought-signature round trip, overload retry). Live: tasks and a workflow ran on `gemini-3.6-flash` |
| Database | — |
| APIs | — |
| Agents | Research and Sales agents ran on `gemini-3.6-flash` |
| Tools | All non-server tools |
| Security | Overload retry (1 s, 3 s) on 500/502/503/504; safe error mapping |
| Tests | `unit/test_gemini_provider.py` (14) |
| Status | **Implemented and verified** (live run on 2026-12-08 and automated tests) |
| Limitations | Gemini can't use `web.search`/`web.fetch`; free-tier use may be reviewed by Google |

### F-16 Model catalog (4 Claude, 3 Gemini models)

| Field | Evidence |
| --- | --- |
| Purpose | List the models agents may use, with limits and prices |
| Frontend | Agent Studio model selector |
| Backend | `ai/catalog.py` (`MODELS`, `fit_to_providers`) |
| Database | — |
| APIs | `GET /ai/catalog` |
| Agents | All agents |
| Tools | — |
| Security | — |
| Tests | `unit/test_agents_and_tools.py` |
| Status | **Implemented and verified** (live run on 2026-12-08 and automated tests) |
| Limitations | Gemini priced at $0 (free tier) in cost estimates |

### F-17 Versioned agent registry (immutable versions)

| Field | Evidence |
| --- | --- |
| Purpose | Edit agents safely and know which version ran |
| Frontend | `/agents`, `/agents/[agentId]` |
| Backend | `apps/api/app/agents/service.py`, `schemas/agents.py` (`AgentConfig` validation). Live: Research and Sales agents moved to versions 2–4 |
| Database | `agents`, `agent_versions` |
| APIs | `/agents*` |
| Agents | All agents |
| Tools | — |
| Security | Versions are immutable; each run records the version used |
| Tests | `integration/test_agents.py` |
| Status | **Implemented and verified** (live run on 2026-12-08 and automated tests) |
| Limitations | — |

### F-18 10 agent templates

| Field | Evidence |
| --- | --- |
| Purpose | Start from ready-made agent roles |
| Frontend | `/agents` (Add from template) |
| Backend | `apps/api/app/agents/templates.py` (Supervisor, Research, Sales, Customer Success, Marketing, Finance, Operations, Executive, Knowledge, Compliance). Detail: [04-agents-integrations-workflows.md](04-agents-integrations-workflows.md) |
| Database | `agents` |
| APIs | `POST /agents/from-template` |
| Agents | Supervisor, Research, Sales, Customer Success, Marketing, Finance, Operations, Executive, Knowledge, Compliance |
| Tools | Per template (see `04b-tool-registry.md`) |
| Security | Each template has a fixed tool allowlist |
| Tests | `integration/test_agents.py` |
| Status | **Implemented and verified** (live run on 2026-12-08 and automated tests) |
| Limitations | Compliance Agent has no tools; only Research and Sales were run live |

### F-19 Agent Studio (edit, version history, test run)

| Field | Evidence |
| --- | --- |
| Purpose | Change an agent's instructions, model and tools and try it |
| Frontend | `components/agents/agent-studio.tsx`, `agent-test-panel.tsx` |
| Backend | UI `/agents/[agentId]` (`components/agents/agent-studio.tsx`, `agent-test-panel.tsx`); `routes/agents.py` `test_agent` (one real model call, no tools, rate-limited) |
| Database | `usage_records` |
| APIs | `POST /agents/{id}/test` |
| Agents | Any agent |
| Tools | — |
| Security | Test runs rate-limited 30/hour/org; admin-only edits |
| Tests | `integration/test_agents.py`, web `agents.test.tsx` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | Test run is a single model call without tools |

### F-20 Tool framework and registry (38 tools)

| Field | Evidence |
| --- | --- |
| Purpose | Give agents typed, permissioned actions |
| Frontend | — |
| Backend | `apps/api/app/tools/registry.py` (`ToolSpec`, `ToolContext`), `tools/builtin.py`. Live: `crm.search_contacts`, `executive.overview` and others called by Gemini agents |
| Database | `tool_calls` |
| APIs | — |
| Agents | All agents |
| Tools | 38 tools: 28 Level 0, 4 Level 1, 6 Level 2 |
| Security | Tool input validated against a schema; 30 s per-tool timeout |
| Tests | `unit/test_agents_and_tools.py`, `integration/test_runtime.py` |
| Status | **Implemented and verified** (live run on 2026-12-08 and automated tests) |
| Limitations | — |

### F-21 Supervisor delegation (depth 0 only)

| Field | Evidence |
| --- | --- |
| Purpose | Let a Supervisor hand work to specialists |
| Frontend | Delegation appears in the run timeline |
| Backend | `apps/api/app/runtime/engine.py` (`DELEGATE_TOOL`, `_delegate`; only a Supervisor at depth 0 may delegate) |
| Database | `agent_runs.parent_run_id` |
| APIs | — |
| Agents | Supervisor |
| Tools | `delegate` (internal) |
| Security | Only depth 0 may delegate; only to active agents in the same organization |
| Tests | `integration/test_runtime.py::test_supervisor_delegates_to_specialist` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | Single level of delegation; Supervisor wasn't run live |

### F-22 Prompt-injection boundary

| Field | Evidence |
| --- | --- |
| Purpose | Stop content from emails, pages or tools from steering agents |
| Frontend | — |
| Backend | `apps/api/app/ai/prompts.py` (`build_system_prompt`: tool output and inbound content treated as data); `runtime/inbound.py`, `runtime/workflows.py` wrap external text |
| Database | — |
| APIs | — |
| Agents | All agents |
| Tools | All tools that return external text |
| Security | Platform rules first; external content marked as data (S-24) |
| Tests | `unit/test_agents_and_tools.py::test_system_prompt_puts_platform_rules_before_org_instructions`, `integration/test_inbound_triggers.py` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | Reduces but doesn't eliminate prompt-injection risk |

### F-23 Server-side web search/fetch

| Field | Evidence |
| --- | --- |
| Purpose | Let Claude agents search and read the web |
| Frontend | — |
| Backend | Anthropic server tools `web.search`, `web.fetch` (`tools/builtin.py`); rejected for non-Claude models by `AgentConfig` validator |
| Database | — |
| APIs | — |
| Agents | Research, Sales, Marketing |
| Tools | `web.search`, `web.fetch` |
| Security | Run on Anthropic's servers; refused for Gemini agents |
| Tests | `unit/test_gemini_provider.py::test_claude_only_tools_are_refused_for_gemini_agents` |
| Status | **Requires external credentials or configuration** (tested against mocked provider HTTP) |
| Limitations | Needs Claude with credits |

### F-24 Token usage and estimated cost

| Field | Evidence |
| --- | --- |
| Purpose | Show token use and estimated cost |
| Frontend | `/settings/billing` Plan & Usage (`usage-view.tsx`), `/activity` |
| Backend | `usage_records`; UI `/settings/billing` (`components/insights/usage-view.tsx`). Gemini models are priced at 0 (free tier) |
| Database | `usage_records` |
| APIs | `GET /usage` |
| Agents | — |
| Tools | — |
| Security | — |
| Tests | `integration/test_team.py`, `integration/test_plans.py`, `integration/test_agents.py` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | Estimate at list price; not billing |

### F-25 Long-term agent memory

| Field | Evidence |
| --- | --- |
| Purpose | Remember context across tasks |
| Frontend | Follow-up box in Tasks |
| Backend | Only conversation continuation: `follow_up_of` links tasks into a conversation (`services/tasks.py`). No cross-task memory store |
| Database | `tasks.conversation_id` |
| APIs | `POST /tasks` `follow_up_of` |
| Agents | All agents |
| Tools | — |
| Security | — |
| Tests | `integration/test_runtime.py::test_follow_up_carries_conversation_history` |
| Status | **Partially implemented** (see limitations) |
| Limitations | Only conversation follow-ups; no long-term memory store |


## Task runtime and worker

### F-26 Task submission (per-org hourly limit)

| Field | Evidence |
| --- | --- |
| Purpose | Ask an agent to do work |
| Frontend | Dashboard task composer, `/tasks` |
| Backend | `services/tasks.py`, `routes/tasks.py`; `TASKS_PER_HOUR` (default 60). Live: three tasks submitted |
| Database | `tasks` |
| APIs | `POST /tasks` |
| Agents | All agents |
| Tools | — |
| Security | 60 tasks/hour/org; monthly token limit; role check |
| Tests | `integration/test_runtime.py` |
| Status | **Implemented and verified** (live run on 2026-12-08 and automated tests) |
| Limitations | — |

### F-27 Durable worker with leases

| Field | Evidence |
| --- | --- |
| Purpose | Run tasks reliably in the background |
| Frontend | — |
| Backend | `apps/api/app/worker.py` (`claim` with `UPDATE … FOR UPDATE SKIP LOCKED … RETURNING`, `reap_expired_leases`; lease 120 s, concurrency 2). Live: worker ran every task |
| Database | `tasks` |
| APIs | — |
| Agents | All agents |
| Tools | — |
| Security | Claims with `SKIP LOCKED`; 120 s lease; lost leases marked `worker_lost` |
| Tests | `integration/test_runtime.py` |
| Status | **Implemented and verified** (live run on 2026-12-08 and automated tests) |
| Limitations | No automatic retry (by design) |

### F-28 Policy-checked agent loop with limits

| Field | Evidence |
| --- | --- |
| Purpose | Keep agent runs bounded and policy-checked |
| Frontend | — |
| Backend | `runtime/engine.py` (`_loop`, max steps, token budget, timeout, 20,000-char tool-result cap), `runtime/executor.py` (runs as the task's creator in a tenant session) |
| Database | `agent_runs`, `tool_calls` |
| APIs | — |
| Agents | All agents |
| Tools | All tools |
| Security | Max steps, token budget, timeout, 20,000-char tool-result cap |
| Tests | `integration/test_runtime.py::test_step_limit_stops_runaway_agents` |
| Status | **Implemented and verified** (live run on 2026-12-08 and automated tests) |
| Limitations | — |

### F-29 Run events and live timeline

| Field | Evidence |
| --- | --- |
| Purpose | Watch what an agent is doing |
| Frontend | `/command-center` (`command-center.tsx`) |
| Backend | `runtime/recorder.py`; UI `/command-center` (`components/tasks/command-center.tsx`) |
| Database | `run_events` |
| APIs | `GET /tasks/{id}/timeline`, `/runs/{id}/events` |
| Agents | All agents |
| Tools | — |
| Security | Events append-only; only creator/worker writes |
| Tests | `integration/test_runtime.py`, web `tasks.test.tsx` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | Polling, not push |

### F-30 Cancel and retry

| Field | Evidence |
| --- | --- |
| Purpose | Stop a task or try again |
| Frontend | Task detail actions |
| Backend | `routes/tasks.py` `cancel_task`, `retry_task` (retry creates a new task) |
| Database | `tasks` |
| APIs | `POST /tasks/{id}/cancel`, `/retry` |
| Agents | — |
| Tools | — |
| Security | Cancel checked before every model turn |
| Tests | `integration/test_runtime.py` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | Retry creates a new task |

### F-31 Tasks page and conversations

| Field | Evidence |
| --- | --- |
| Purpose | Browse tasks and conversations |
| Frontend | `/tasks` (`tasks-view.tsx`) |
| Backend | UI `/tasks` (`components/tasks/tasks-view.tsx`) |
| Database | `tasks` |
| APIs | `GET /tasks`, `/tasks/conversations` |
| Agents | — |
| Tools | — |
| Security | — |
| Tests | web `tasks.test.tsx` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | — |

### F-32 Honest "no provider" behaviour

| Field | Evidence |
| --- | --- |
| Purpose | Be honest when no AI provider is set up |
| Frontend | Platform status card on the dashboard |
| Backend | `ai/provider.py` `NO_PROVIDER_MESSAGE`; 503 `provider_not_configured` |
| Database | — |
| APIs | task/test/workflow routes |
| Agents | — |
| Tools | — |
| Security | 503 `provider_not_configured`; nothing pretends to run |
| Tests | `integration/test_agents.py` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | — |

### F-33 Agent Activity page

| Field | Evidence |
| --- | --- |
| Purpose | See agent activity over time |
| Frontend | `/activity` (`activity-view.tsx`) |
| Backend | UI `/activity` (`components/insights/activity-view.tsx`) |
| Database | `agent_runs` |
| APIs | `GET /activity/stats` |
| Agents | — |
| Tools | — |
| Security | — |
| Tests | `integration/test_team.py::test_activity_and_usage_reflect_recorded_runs` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | — |


## Governance and approvals

### F-34 Action levels and policy engine

| Field | Evidence |
| --- | --- |
| Purpose | Decide which actions run, wait or are refused |
| Frontend | Action policy card on `/settings/organization` |
| Backend | `apps/api/app/tools/policy.py` (`evaluate_tool_call`): L0 allow, L1 approval unless `auto_execute_level_1`, L2 always approval, off-allowlist denied. Live: `drafts.create` (L1) went to approval |
| Database | `tool_calls` |
| APIs | — |
| Agents | All agents |
| Tools | All 38 tools by level |
| Security | Model can't change the decision (S-16) |
| Tests | `unit/test_governance.py`, `integration/test_runtime.py::test_tool_outside_allowlist_is_denied` |
| Status | **Implemented and verified** (live run on 2026-12-08 and automated tests) |
| Limitations | — |

### F-35 Approval gateway with payload hash

| Field | Evidence |
| --- | --- |
| Purpose | Make sure a person approves exactly what will run |
| Frontend | `/approvals` (`approval-card.tsx` shows payload and hash) |
| Backend | `services/approvals.py` (`payload_hash` = SHA-256 of canonical JSON, `approve_and_execute` requires the reviewed hash). Live: a pending approval with stored hash |
| Database | `approvals` |
| APIs | `/approvals*` |
| Agents | Agents with Level 1/2 tools |
| Tools | `gmail.send`, `outlook.send_mail`, `calendar.create_event`, `outlook.create_event`, `slack.post_message`, `webhook.send`, Level 1 tools |
| Security | SHA-256 of canonical JSON; payload column immutable in the database (S-17) |
| Tests | `integration/test_approvals.py` (incl. `test_database_forbids_payload_edits_even_for_admins`) |
| Status | **Implemented and verified** (live run on 2026-12-08 and automated tests) |
| Limitations | — |

### F-36 Approval expiry (1–168 h, default 24 h)

| Field | Evidence |
| --- | --- |
| Purpose | Stop stale requests from being approved |
| Frontend | Expiry shown on approval cards |
| Backend | `runtime/recorder.py` (`expires_at`), `schemas/organizations.py` `approval_ttl_hours`; `services/approvals.py` `_effective_status` |
| Database | `approvals` |
| APIs | — |
| Agents | — |
| Tools | — |
| Security | Expired approvals can't be approved |
| Tests | `integration/test_approvals.py` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | — |

### F-37 Idempotent execution of approved actions

| Field | Evidence |
| --- | --- |
| Purpose | Never run an approved action twice |
| Frontend | — |
| Backend | `ToolContext.idempotency_key`; webhooks send it (`integrations/webhooks.py` `deliver`) |
| Database | `approvals` |
| APIs | — |
| Agents | — |
| Tools | Level 2 tools |
| Security | Approval id used as idempotency key; single conditional status update (S-18) |
| Tests | `integration/test_approvals.py::test_approving_exact_payload_executes_once_with_signature`, `integration/test_microsoft.py::test_send_is_idempotent_per_approval` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | — |

### F-38 Approvals inbox

| Field | Evidence |
| --- | --- |
| Purpose | Review and decide pending actions |
| Frontend | `/approvals` (`approvals-view.tsx`) |
| Backend | UI `/approvals` (`components/approvals/approvals-view.tsx`, `approval-card.tsx`) |
| Database | `approvals` |
| APIs | `/approvals*` |
| Agents | — |
| Tools | — |
| Security | Admin+ to decide |
| Tests | web `approval-card.test.tsx` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | No mobile/email notification of new approvals |

### F-39 Organization action policy (Level 1 auto-run, TTL)

| Field | Evidence |
| --- | --- |
| Purpose | Choose how cautious the organization is |
| Frontend | `action-policy-card.tsx` |
| Backend | `routes/organizations.py` `update_settings`; UI `components/modules/action-policy-card.tsx` |
| Database | `organizations` |
| APIs | `PATCH /organizations/{id}/settings` |
| Agents | — |
| Tools | Level 1 tools |
| Security | Admin-only; audited `organization.policy_updated` |
| Tests | `unit/test_governance.py` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | — |

### F-40 Audit log and CSV export

| Field | Evidence |
| --- | --- |
| Purpose | Record who did what |
| Frontend | `/audit-logs` (`audit-log-view.tsx`), CSV export |
| Backend | `services/audit.py`, `services/audit_logs.py`; UI `/audit-logs` |
| Database | `audit_logs` |
| APIs | `GET /audit-logs`, `/audit-logs/export` |
| Agents | — |
| Tools | — |
| Security | Append-only for the app role (S-15) |
| Tests | `integration/test_admin_tools.py` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | No external log shipping |

### F-41 Internal drafts

| Field | Evidence |
| --- | --- |
| Purpose | Let agents write drafts for people to use |
| Frontend | Drafts shown in integrations area |
| Backend | `tools/builtin.py` `drafts.create` (L1); `routes/integrations.py` drafts routes |
| Database | `drafts` |
| APIs | `GET /drafts`, `PATCH /drafts/{id}` |
| Agents | Sales, Customer Success |
| Tools | `drafts.create` (Level 1) |
| Security | Level 1: approval unless auto-run is on |
| Tests | `integration/test_crm_knowledge.py::test_agent_writes_need_approval_and_are_marked` (no test calls the `/drafts` routes directly) |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | No test calls the `/drafts` routes directly |


## Workflows

### F-42 Multi-step workflows (≤ 10 steps) with conditions

| Field | Evidence |
| --- | --- |
| Purpose | Chain agent steps into a procedure |
| Frontend | `/workflows` (`workflows-view.tsx`, `workflow-editor.tsx`) |
| Backend | `services/workflows.py`, `runtime/workflows.py`; conditions `always`, `previous_contains`, `previous_not_contains` (`schemas/workflows.py`). Live: "Hot lead follow-up" ran 2 steps |
| Database | `workflows`, `workflow_runs` |
| APIs | `/workflows*`, `/workflow-runs*` |
| Agents | Any agent per step |
| Tools | Per step's agent |
| Security | Each step is an ordinary task: same policy and approvals |
| Tests | `integration/test_workflows.py` |
| Status | **Implemented and verified** (live run on 2026-12-08 and automated tests) |
| Limitations | Conditions are substring matches (D-12); max 10 steps |

### F-43 Manual trigger

| Field | Evidence |
| --- | --- |
| Purpose | Start a workflow by hand |
| Frontend | Run button on `/workflows` |
| Backend | `routes/workflows.py` `start_run`. Live |
| Database | `workflow_runs` |
| APIs | `POST /workflows/{id}/runs` |
| Agents | — |
| Tools | — |
| Security | Member+ |
| Tests | `integration/test_workflows.py` |
| Status | **Implemented and verified** (live run on 2026-12-08 and automated tests) |
| Limitations | — |

### F-44 Schedule trigger (every 15 min to 7 days)

| Field | Evidence |
| --- | --- |
| Purpose | Run a workflow on a timer |
| Frontend | Schedule fields in the workflow editor |
| Backend | `runtime/workflows.py` `start_due_schedules` |
| Database | `workflows` |
| APIs | — |
| Agents | — |
| Tools | — |
| Security | Runs as the workflow's run-as user |
| Tests | `integration/test_workflows.py` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | Interval only (15 min–7 days), no cron expressions |

### F-45 Webhook trigger (secret URL, 16 KB, rate-limited)

| Field | Evidence |
| --- | --- |
| Purpose | Start a workflow from another system |
| Frontend | Webhook URL shown once in the editor |
| Backend | `routes/workflows.py` `workflow_hook`, `rotate_hook` |
| Database | `workflows` |
| APIs | `POST /hooks/workflows/{token}` |
| Agents | — |
| Tools | — |
| Security | 256-bit secret, hash stored, 16 KB, 30/min (S-23) |
| Tests | `integration/test_workflows.py::test_event_webhook` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | — |

### F-46 Inbound email (Gmail, Outlook) and Slack triggers (polled every 120 s)

| Field | Evidence |
| --- | --- |
| Purpose | Start a workflow from new email or Slack messages |
| Frontend | Trigger type in the workflow editor |
| Backend | `apps/api/app/runtime/inbound.py` |
| Database | `workflows` |
| APIs | — |
| Agents | — |
| Tools | `gmail.*`, `outlook.*`, `slack.*` read tools |
| Security | Inbound content is untrusted data |
| Tests | `integration/test_inbound_triggers.py` |
| Status | **Requires external credentials or configuration** (tested against mocked provider HTTP) |
| Limitations | Polled every 120 s; needs connected accounts |

### F-47 Visual workflow builder

| Field | Evidence |
| --- | --- |
| Purpose | Design workflows visually |
| Frontend | `workflow-editor.tsx` (form) |
| Backend | Form-based builder in `components/workflows/workflows-view.tsx` (ordered steps); no drag-and-drop canvas |
| Database | — |
| APIs | — |
| Agents | — |
| Tools | — |
| Security | — |
| Tests | web `workflows.test.tsx` |
| Status | **Partially implemented** (see limitations) |
| Limitations | No drag-and-drop canvas |


## Business modules

### F-48 Dashboard (overview)

| Field | Evidence |
| --- | --- |
| Purpose | See the platform's state at a glance |
| Frontend | `/` (`components/dashboard/*`) |
| Backend | UI `/` (`components/dashboard/*`: platform status, setup checklist, task composer, counts). Live |
| Database | — |
| APIs | `/health/ready`, `/tasks/stats` |
| Agents | — |
| Tools | — |
| Security | — |
| Tests | web `platform-status.test.tsx` |
| Status | **Implemented and verified** (live run on 2026-12-08 and automated tests) |
| Limitations | — |

### F-49 AI Command Center

| Field | Evidence |
| --- | --- |
| Purpose | Follow agents' work live |
| Frontend | `/command-center` |
| Backend | UI `/command-center` (`components/tasks/command-center.tsx`) |
| Database | `tasks`, `run_events` |
| APIs | `/tasks*`, `/runs*` |
| Agents | All agents |
| Tools | — |
| Security | — |
| Tests | web `tasks.test.tsx` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | — |

### F-50 CRM contacts and append-only interactions

| Field | Evidence |
| --- | --- |
| Purpose | Keep customer records and history |
| Frontend | `/intelligence/customers`, `/intelligence/sales` |
| Backend | `services/crm.py`; tools in `tools/business.py`. Live: agent answer matched `contacts` |
| Database | `contacts`, `interactions` |
| APIs | `/crm/contacts*` |
| Agents | Sales, Customer Success, Research, Executive |
| Tools | `crm.search_contacts`, `crm.get_contact`, `crm.log_interaction` |
| Security | Interactions append-only; agent-written entries marked |
| Tests | `integration/test_crm_knowledge.py` |
| Status | **Implemented and verified** (live run on 2026-12-08 and automated tests) |
| Limitations | No company/account object separate from contacts |

### F-51 Deals and pipeline (exact per-currency totals)

| Field | Evidence |
| --- | --- |
| Purpose | Track deals and pipeline value |
| Frontend | `/intelligence/sales` (`sales-view.tsx`) |
| Backend | `services/crm.py`; `crm.pipeline_summary` tool. Live: won deal $1,234.50 matched |
| Database | `deals` |
| APIs | `/crm/deals*`, `/crm/pipeline` |
| Agents | Sales, Research, Executive |
| Tools | `crm.pipeline_summary` |
| Security | Integer minor units per currency |
| Tests | `integration/test_crm_knowledge.py` |
| Status | **Implemented and verified** (live run on 2026-12-08 and automated tests) |
| Limitations | — |

### F-52 Follow-ups

| Field | Evidence |
| --- | --- |
| Purpose | Never miss a follow-up |
| Frontend | Follow-ups list on Sales/Customers pages |
| Backend | `services/crm.py`; tools `crm.follow_ups`, `crm.set_follow_up` |
| Database | `contacts` |
| APIs | `GET /crm/follow-ups` |
| Agents | Sales, Customer Success |
| Tools | `crm.follow_ups`, `crm.set_follow_up` (L1) |
| Security | Agent changes need approval unless auto-run |
| Tests | `integration/test_crm_knowledge.py` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | — |

### F-53 Referrals (BNI-style) and partner summary

| Field | Evidence |
| --- | --- |
| Purpose | Track referrals given and received (BNI style) |
| Frontend | Referrals section on Sales page |
| Backend | `services/crm.py`; tool `crm.referral_summary` |
| Database | `referrals` |
| APIs | `/crm/referrals*` |
| Agents | Sales, Executive |
| Tools | `crm.referral_summary` |
| Security | — |
| Tests | `integration/test_crm_knowledge.py` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | No automatic referral matching |

### F-54 Sales and Customer Intelligence pages

| Field | Evidence |
| --- | --- |
| Purpose | Sales and customer views |
| Frontend | `sales-view.tsx`, `customers-view.tsx` |
| Backend | UI `/intelligence/sales` (`components/crm/sales-view.tsx`), `/intelligence/customers` (`components/crm/customers-view.tsx`) |
| Database | CRM tables |
| APIs | `/crm/*` |
| Agents | — |
| Tools | — |
| Security | — |
| Tests | web `crm.test.tsx` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | — |

### F-55 Knowledge base: text, PDF and DOCX uploads, sections

| Field | Evidence |
| --- | --- |
| Purpose | Store business documents for agents to cite |
| Frontend | `/knowledge/documents` (`documents-view.tsx`) |
| Backend | `services/knowledge.py`, `services/pdf_text.py` (pypdf, no OCR), `services/docx_text.py`; UI `/knowledge/documents` |
| Database | `knowledge_documents`, `knowledge_chunks` |
| APIs | `/knowledge/documents*` |
| Agents | Knowledge, Research, Customer Success, Marketing, Operations |
| Tools | `knowledge.search` |
| Security | Extension allowlist, 2 MB limit, DOCX entity refusal, PDF caps (S-25) |
| Tests | `integration/test_crm_knowledge.py`, `unit/test_pdf_text.py`, `unit/test_docx_text.py`, `unit/test_knowledge_text.py` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | No OCR; original files not stored |

### F-56 Keyword search with citations

| Field | Evidence |
| --- | --- |
| Purpose | Find passages with citations |
| Frontend | `/knowledge` (`knowledge-search.tsx`) |
| Backend | PostgreSQL full-text search on `knowledge_chunks.search_vector` (tsvector); tool `knowledge.search`; UI `/knowledge` |
| Database | `knowledge_chunks` |
| APIs | `GET /knowledge/search` |
| Agents | Knowledge, Research and others |
| Tools | `knowledge.search` |
| Security | — |
| Tests | `integration/test_crm_knowledge.py`, web `knowledge.test.tsx` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | Keyword (full-text) only |

### F-57 Semantic (vector) search

| Field | Evidence |
| --- | --- |
| Purpose | Find passages by meaning |
| Frontend | — |
| Backend | `vector` extension installed (migration 0001) but **no vector column or embeddings code exists**. Roadmap: "Planned (needs an embeddings provider)" |
| Database | — |
| APIs | — |
| Agents | — |
| Tools | — |
| Security | — |
| Tests | — |
| Status | **Planned** (roadmap or in-app 'planned' label) |
| Limitations | Planned: no vector column, no embeddings |

### F-58 Finance ledger with admin voids

| Field | Evidence |
| --- | --- |
| Purpose | Record income and expenses exactly |
| Frontend | `/intelligence/finance` (`finance-view.tsx`) |
| Backend | `services/finance.py`, `apps/api/app/core/money.py` (integer minor units). Live: income $860.88 (2 transactions) matched |
| Database | `finance_transactions` |
| APIs | `/finance/transactions*` |
| Agents | Finance, Research, Executive |
| Tools | `finance.summary`, `finance.list_transactions` |
| Security | Integer minor units; voids keep who and why |
| Tests | `integration/test_finance.py`, `unit/test_finance_calc.py` |
| Status | **Implemented and verified** (live run on 2026-12-08 and automated tests) |
| Limitations | — |

### F-59 CSV import with preview

| Field | Evidence |
| --- | --- |
| Purpose | Import bank CSVs safely |
| Frontend | Import dialog on Finance page |
| Backend | `services/imports.py` |
| Database | `finance_imports` |
| APIs | `/finance/imports` |
| Agents | — |
| Tools | — |
| Security | Same file twice refused (sha256); all-or-nothing |
| Tests | `integration/test_finance.py` (CSV preview, commit, duplicates, all-or-nothing) |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | — |

### F-60 Budgets, receivables, invoices with exact tax

| Field | Evidence |
| --- | --- |
| Purpose | Budgets, receivables and invoices |
| Frontend | Finance page tabs |
| Backend | `services/finance.py`; tools `finance.budget_status`, `finance.receivables` |
| Database | `finance_budgets`, `finance_invoices` |
| APIs | `/finance/budgets*`, `/finance/invoices*`, `/finance/receivables` |
| Agents | Finance, Executive |
| Tools | `finance.budget_status`, `finance.receivables` |
| Security | Exact tax rounding once on subtotal |
| Tests | `integration/test_finance.py` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | No invoice sending or payments |

### F-61 Multi-currency with recorded exchange rates

| Field | Evidence |
| --- | --- |
| Purpose | Report across currencies |
| Frontend | Exchange rates panel (`exchange-rates.tsx`) |
| Backend | `apps/api/app/core/fx.py`; no live rate feed |
| Database | `finance_exchange_rates` |
| APIs | `/finance/exchange-rates*` |
| Agents | Finance |
| Tools | — |
| Security | Missing rates make totals null rather than guessed |
| Tests | `integration/test_exchange_rates.py`, `unit/test_fx.py` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | Rates are entered by people; no live feed |

### F-62 Finance Intelligence page

| Field | Evidence |
| --- | --- |
| Purpose | Finance overview |
| Frontend | `finance-view.tsx` |
| Backend | UI `/intelligence/finance` (`components/finance/finance-view.tsx`) |
| Database | finance tables |
| APIs | `/finance/*` |
| Agents | — |
| Tools | — |
| Security | — |
| Tests | web `finance.test.tsx` (13) |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | — |

### F-63 Marketing campaigns, content, hash-bound review, calendar, recorded results

| Field | Evidence |
| --- | --- |
| Purpose | Plan campaigns and review content |
| Frontend | `/intelligence/marketing` (`marketing-view.tsx`) |
| Backend | `services/marketing.py` (`content_hash`); UI `/intelligence/marketing` |
| Database | `marketing_campaigns`, `marketing_content`, `marketing_results` |
| APIs | `/marketing/*` |
| Agents | Marketing, Research |
| Tools | `marketing.list_campaigns`, `marketing.list_content`, `marketing.campaign_performance`, `marketing.draft_content` (L1) |
| Security | Approval bound to content hash; edits reset approval |
| Tests | `integration/test_marketing.py`, `unit/test_marketing_calc.py`, web `marketing.test.tsx` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | Results are entered by people |

### F-64 Publishing to social/email platforms, channel analytics import

| Field | Evidence |
| --- | --- |
| Purpose | Publish and pull analytics automatically |
| Frontend | — |
| Backend | Roadmap Phase 3/4 "Planned". `POST /marketing/content/{id}/published` only **records** that something was published |
| Database | — |
| APIs | — |
| Agents | — |
| Tools | — |
| Security | — |
| Tests | — |
| Status | **Planned** (roadmap or in-app 'planned' label) |
| Limitations | Planned |

### F-65 Operations Intelligence (health, backlog, rule-based findings)

| Field | Evidence |
| --- | --- |
| Purpose | Spot operational problems |
| Frontend | `/intelligence/operations` (`operations-view.tsx`) |
| Backend | `services/operations.py`; tools `operations.overview`, `operations.recent_failures`; UI `/intelligence/operations` |
| Database | reads tasks, approvals, workflows |
| APIs | `GET /operations/overview` |
| Agents | Operations, Executive |
| Tools | `operations.overview`, `operations.recent_failures` |
| Security | — |
| Tests | `integration/test_operations.py`, `unit/test_operations_rules.py` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | Rule-based findings, no forecasting |

### F-66 Executive overview (cross-module figures, rule-based risks)

| Field | Evidence |
| --- | --- |
| Purpose | One view of the business |
| Frontend | `/intelligence/executive` (`executive-view.tsx`) |
| Backend | `services/executive.py`; tool `executive.overview`. Live: the Research Agent used it and figures matched the database |
| Database | reads all modules |
| APIs | `GET /executive/overview` |
| Agents | Executive, Research |
| Tools | `executive.overview` |
| Security | — |
| Tests | `integration/test_executive.py`, `unit/test_executive_rules.py` |
| Status | **Implemented and verified** (live run on 2026-12-08 and automated tests) |
| Limitations | — |

### F-67 Executive briefings (hashed fact snapshot, unverified-number check)

| Field | Evidence |
| --- | --- |
| Purpose | AI briefings that can't invent numbers unnoticed |
| Frontend | Briefings on the Executive page |
| Backend | `services/executive.py` (`unverified_numbers`); UI `/intelligence/executive` |
| Database | `executive_reports` |
| APIs | `/executive/reports*` |
| Agents | Executive |
| Tools | `executive.overview` |
| Security | Numbers not in the hashed fact sheet are flagged |
| Tests | `integration/test_executive.py` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | Flags, doesn't block, unverified numbers |

### F-68 Insights (shared helpers)

| Field | Evidence |
| --- | --- |
| Purpose | Shared calculation helpers for insight pages |
| Frontend | — |
| Backend | `services/insights.py` |
| Database | — |
| APIs | — |
| Agents | — |
| Tools | — |
| Security | — |
| Tests | covered via module tests |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | — |

### F-69 Research page

| Field | Evidence |
| --- | --- |
| Purpose | Saved research reports |
| Frontend | `/research` (`module-page.tsx`) |
| Backend | `/research` renders `ModulePage` with "Planned · Phase 3" (fixed from Phase 1, D-09) (`components/modules/module-page.tsx`). Research itself works through the Research Agent as a task |
| Database | — |
| APIs | — |
| Agents | Research (via tasks) |
| Tools | — |
| Security | — |
| Tests | web `module-page.test.tsx` |
| Status | **Partially implemented** (see limitations) |
| Limitations | Placeholder page; research runs as tasks |


## Integrations

### F-70 OAuth framework (single-use state, PKCE, encrypted tokens, refresh, revoke on disconnect)

| Field | Evidence |
| --- | --- |
| Purpose | Connect external accounts safely |
| Frontend | `/integrations` Connect buttons |
| Backend | `apps/api/app/integrations/oauth.py` (`PROVIDERS`), `routes/connections.py`, `core/crypto.py` (MultiFernet) |
| Database | `integration_connections` |
| APIs | — |
| Agents | — |
| Tools | — |
| Security | Single-use state, PKCE, encrypted tokens, revoke on disconnect (S-19, S-20) |
| Tests | `integration/test_connections.py` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | Needs the operator's OAuth apps |

### F-71 Google Workspace: Gmail search/read/send, Calendar list/create

| Field | Evidence |
| --- | --- |
| Purpose | Use Gmail and Google Calendar |
| Frontend | `/integrations` |
| Backend | `tools/google.py`; scopes `gmail.readonly`, `gmail.send`, `calendar.events` |
| Database | `integration_connections` |
| APIs | — |
| Agents | Agents given Google tools |
| Tools | `gmail.search`, `gmail.read`, `gmail.send` (L2), `calendar.list_events`, `calendar.create_event` (L2) |
| Security | Sends and events need approval |
| Tests | `integration/test_connections.py`, `unit/test_google_text.py` |
| Status | **Requires external credentials or configuration** (tested against mocked provider HTTP) |
| Limitations | Never connected to a real Google account here |

### F-72 Microsoft 365: Outlook mail search/read/send, calendar list/create

| Field | Evidence |
| --- | --- |
| Purpose | Use Outlook mail and calendar |
| Frontend | `/integrations` |
| Backend | `tools/microsoft.py`; scopes `Mail.Read`, `Mail.Send`, `Calendars.ReadWrite` |
| Database | `integration_connections` |
| APIs | — |
| Agents | Agents given Microsoft tools |
| Tools | `outlook.search_mail`, `outlook.read_mail`, `outlook.send_mail` (L2), `outlook.list_events`, `outlook.create_event` (L2) |
| Security | Sends and events need approval; idempotent send |
| Tests | `integration/test_microsoft.py` |
| Status | **Requires external credentials or configuration** (tested against mocked provider HTTP) |
| Limitations | Never connected to a real Microsoft account here |

### F-73 Slack: list/read channels, post

| Field | Evidence |
| --- | --- |
| Purpose | Read and post in Slack |
| Frontend | `/integrations` |
| Backend | `tools/slack.py` |
| Database | `integration_connections` |
| APIs | — |
| Agents | Agents given Slack tools |
| Tools | `slack.list_channels`, `slack.read_channel`, `slack.post_message` (L2) |
| Security | Posts need approval |
| Tests | `integration/test_connections.py` |
| Status | **Requires external credentials or configuration** (tested against mocked provider HTTP) |
| Limitations | Never connected to a real Slack workspace here |

### F-74 HubSpot import (contacts, deals; add and fill only)

| Field | Evidence |
| --- | --- |
| Purpose | Bring HubSpot contacts and deals in |
| Frontend | Import button on `/integrations` |
| Backend | `services/integrations.py`, `routes/connections.py` `sync_hubspot` |
| Database | `integration_syncs` |
| APIs | — |
| Agents | — |
| Tools | — |
| Security | Add and fill empty fields only; one transaction |
| Tests | `integration/test_imports.py` |
| Status | **Requires external credentials or configuration** (tested against mocked provider HTTP) |
| Limitations | One-way import |

### F-75 QuickBooks Online import into the ledger

| Field | Evidence |
| --- | --- |
| Purpose | Bring QuickBooks transactions into the ledger |
| Frontend | Import button on `/integrations` |
| Backend | `routes/connections.py` `sync_quickbooks` |
| Database | `integration_syncs`, `finance_transactions` |
| APIs | — |
| Agents | — |
| Tools | — |
| Security | One transaction; failures roll back |
| Tests | `integration/test_imports.py` |
| Status | **Requires external credentials or configuration** (tested against mocked provider HTTP) |
| Limitations | One-way import |

### F-76 Scheduled imports (6 h to 7 days)

| Field | Evidence |
| --- | --- |
| Purpose | Keep imports up to date automatically |
| Frontend | Schedule controls on `/integrations` |
| Backend | `services/sync_schedules.py` |
| Database | `integration_sync_schedules` |
| APIs | — |
| Agents | — |
| Tools | — |
| Security | Run-as admin re-checked each run; disabled if no longer qualified |
| Tests | `integration/test_sync_schedules.py` |
| Status | **Requires external credentials or configuration** (tested against mocked provider HTTP) |
| Limitations | — |

### F-77 Signed outbound webhooks (HMAC, SSRF guard)

| Field | Evidence |
| --- | --- |
| Purpose | Notify other systems with signed events |
| Frontend | Webhooks section on `/integrations` |
| Backend | `apps/api/app/integrations/webhooks.py` (`sign`, `verify`, `ensure_public_target`); tool `webhook.send` (L2) |
| Database | `webhook_endpoints` |
| APIs | — |
| Agents | Agents given `webhook.send` |
| Tools | `webhook.send` (L2) |
| Security | HMAC-SHA256 with timestamp; SSRF guard (S-21, S-22) |
| Tests | `integration/test_approvals.py::test_webhook_management`, `unit/test_governance.py` (SSRF, URL rules) |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | — |

### F-78 WhatsApp Business

| Field | Evidence |
| --- | --- |
| Purpose | WhatsApp messaging |
| Frontend | Shown as planned in the marketplace |
| Backend | Listed in `integrations/catalog.py` with status "planned"; no connector |
| Database | — |
| APIs | — |
| Agents | — |
| Tools | — |
| Security | — |
| Tests | — |
| Status | **Planned** (roadmap or in-app 'planned' label) |
| Limitations | Not built |

### F-79 Xero, bank feeds, two-way CRM/accounting sync

| Field | Evidence |
| --- | --- |
| Purpose | More finance and two-way sync |
| Frontend | — |
| Backend | Roadmap "Planned"; no code |
| Database | — |
| APIs | — |
| Agents | — |
| Tools | — |
| Security | — |
| Tests | — |
| Status | **Planned** (roadmap or in-app 'planned' label) |
| Limitations | Not built |

### F-80 Connected Apps and marketplace pages

| Field | Evidence |
| --- | --- |
| Purpose | See and manage connections |
| Frontend | `integrations-view.tsx` |
| Backend | UI `/integrations`, `/integrations/marketplace` (`components/integrations/integrations-view.tsx`); status reported honestly (`not_configured`, `available`, `error`, `planned`) |
| Database | — |
| APIs | — |
| Agents | — |
| Tools | — |
| Security | Status reported as not configured / connected / error |
| Tests | web `oauth-connections.test.tsx` |
| Status | **Requires external credentials or configuration** (tested against mocked provider HTTP) |
| Limitations | — |


## Administration and operations

### F-81 Plans (Free, Team, Business) with enforced limits

| Field | Evidence |
| --- | --- |
| Purpose | Limit usage by plan |
| Frontend | `plan-usage-card.tsx` |
| Backend | `apps/api/app/core/plans.py`, `services/plans.py`; UI `components/modules/plan-usage-card.tsx` |
| Database | `organizations.plan` |
| APIs | — |
| Agents | — |
| Tools | — |
| Security | Advisory locks avoid races on limits |
| Tests | `integration/test_plans.py` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | No self-serve plan change |

### F-82 Plan changes by operator command

| Field | Evidence |
| --- | --- |
| Purpose | Change an organization's plan |
| Frontend | — |
| Backend | `apps/api/app/cli.py` `set-plan` |
| Database | — |
| APIs | — |
| Agents | — |
| Tools | — |
| Security | Operator CLI only |
| Tests | `integration/test_plans.py::test_only_an_operator_changes_the_plan` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | — |

### F-83 Billing (payment provider, self-serve)

| Field | Evidence |
| --- | --- |
| Purpose | Take payments |
| Frontend | — |
| Backend | Roadmap "Planned". `/settings/billing` ("Plan & Usage") shows the plan, limits and usage |
| Database | — |
| APIs | — |
| Agents | — |
| Tools | — |
| Security | — |
| Tests | — |
| Status | **Planned** (roadmap or in-app 'planned' label) |
| Limitations | Planned |

### F-84 Industry packs (4 packs)

| Field | Evidence |
| --- | --- |
| Purpose | Set up agents and workflows for an industry |
| Frontend | Industry pack picker on `/agents` |
| Backend | `apps/api/app/services/industry.py`, `apps/api/app/agents/industry.py`: professional services, e-commerce, SaaS, real estate |
| Database | `agents`, `workflows` |
| APIs | — |
| Agents | Pack-specific agent configurations |
| Tools | — |
| Security | Pack installs respect plan limits |
| Tests | `integration/test_industry_packs.py`, `unit/test_industry_packs.py` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | Four packs |

### F-85 Credential re-encryption and key rotation

| Field | Evidence |
| --- | --- |
| Purpose | Rotate encryption and signing keys |
| Frontend | — |
| Backend | `cli.py` `rotate-credentials`; `core/crypto.py` `rotate`; JWT key ids in `core/security.py` |
| Database | `integration_connections` |
| APIs | — |
| Agents | — |
| Tools | — |
| Security | MultiFernet re-encryption; JWT key ids (S-19) |
| Tests | `integration/test_admin_tools.py`, `integration/test_hardening.py` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | Keys from environment, no KMS |

### F-86 Backups, restore, restore drill

| Field | Evidence |
| --- | --- |
| Purpose | Recover from data loss |
| Frontend | — |
| Backend | `scripts/backup.sh`, `scripts/restore.sh`, `scripts/backup-drill.sh`, `docs/operations/backup-and-restore.md`. Last drill 2026-12-08: 4 of 4 checks, 40 tables |
| Database | — |
| APIs | — |
| Agents | — |
| Tools | — |
| Security | Drill restores to a scratch database and compares |
| Tests | the drill script itself |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | Scheduling and off-host copies are the operator's job |

### F-87 Health and readiness

| Field | Evidence |
| --- | --- |
| Purpose | Check the platform is alive and ready |
| Frontend | Platform status card |
| Backend | `routes/health.py`, `services/health.py` (PostgreSQL, pgvector, Redis) |
| Database | — |
| APIs | — |
| Agents | — |
| Tools | — |
| Security | Errors don't leak secrets |
| Tests | `unit/test_health.py`, `integration/test_infrastructure.py` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | — |

### F-88 Organization settings page

| Field | Evidence |
| --- | --- |
| Purpose | Rename the organization and set policy |
| Frontend | `/settings/organization` |
| Backend | UI `/settings/organization` |
| Database | `organizations` |
| APIs | — |
| Agents | — |
| Tools | — |
| Security | Admin+ |
| Tests | web `org-views.test.tsx` |
| Status | **Implemented and verified** (automated tests (integration tests use real PostgreSQL and Redis)) |
| Limitations | — |

### F-89 Envelope encryption with a KMS

| Field | Evidence |
| --- | --- |
| Purpose | Hardware-backed key management |
| Frontend | — |
| Backend | Roadmap "Planned"; keys come from environment variables |
| Database | — |
| APIs | — |
| Agents | — |
| Tools | — |
| Security | — |
| Tests | — |
| Status | **Planned** (roadmap or in-app 'planned' label) |
| Limitations | Planned |

### F-90 User preferences (theme, password, devices, 2FA)

| Field | Evidence |
| --- | --- |
| Purpose | Personal settings |
| Frontend | `/preferences` |
| Backend | UI `/preferences`; no notification preferences |
| Database | — |
| APIs | — |
| Agents | — |
| Tools | — |
| Security | — |
| Tests | web `theme-selector.test.tsx` |
| Status | **Partially implemented** (see limitations) |
| Limitations | No notification preferences |


## Infrastructure and delivery

### F-91 Local stack (PostgreSQL+pgvector, Redis, Mailpit)

| Field | Evidence |
| --- | --- |
| Purpose | Run everything locally |
| Frontend | — |
| Backend | `docker-compose.yml`; containers healthy on 2026-12-08 |
| Database | — |
| APIs | — |
| Agents | — |
| Tools | — |
| Security | — |
| Tests | — |
| Status | **Implemented and verified** (live run on 2026-12-08 and automated tests) |
| Limitations | — |

### F-92 Dockerfiles for API and web

| Field | Evidence |
| --- | --- |
| Purpose | Package the apps as containers |
| Frontend | — |
| Backend | `apps/api/Dockerfile`, `apps/web/Dockerfile`; compose `app` profile. Image builds not run in this audit |
| Database | — |
| APIs | — |
| Agents | — |
| Tools | — |
| Security | — |
| Tests | — |
| Status | **Implemented but not independently verified** (files present; not executed in this audit) |
| Limitations | Image builds not run in this audit |

### F-93 CI (GitHub Actions)

| Field | Evidence |
| --- | --- |
| Purpose | Check every change automatically |
| Frontend | — |
| Backend | `.github/workflows/ci.yml`: format, lint, typecheck, tests, build, Alembic upgrade, API integration tests. CI run results not inspected in this audit |
| Database | — |
| APIs | — |
| Agents | — |
| Tools | — |
| Security | — |
| Tests | — |
| Status | **Implemented but not independently verified** (files present; not executed in this audit) |
| Limitations | CI results on GitHub not inspected |

### F-94 Same-origin API proxy

| Field | Evidence |
| --- | --- |
| Purpose | Keep secrets out of the browser |
| Frontend | `apps/web/src/app/api/v1/[...path]/route.ts` |
| Backend | `apps/web/src/app/api/v1/[...path]/route.ts`; the web app holds no secrets |
| Database | — |
| APIs | — |
| Agents | — |
| Tools | — |
| Security | No `NEXT_PUBLIC_` variables (S-26) |
| Tests | — |
| Status | **Implemented and verified** (live run on 2026-12-08 and automated tests) |
| Limitations | — |

### F-95 Production deployment (Vercel + cloud)

| Field | Evidence |
| --- | --- |
| Purpose | Run NEXUS AI for customers |
| Frontend | — |
| Backend | `infrastructure/README.md` says "Target hosting (planned)". No `vercel.json`, no infrastructure-as-code |
| Database | — |
| APIs | — |
| Agents | — |
| Tools | — |
| Security | — |
| Tests | — |
| Status | **Planned** (roadmap or in-app 'planned' label) |
| Limitations | Never deployed; no infrastructure-as-code |

### F-96 `infrastructure/deployment`, `infrastructure/docker`

| Field | Evidence |
| --- | --- |
| Purpose | (Former empty deployment folders) |
| Frontend | — |
| Backend | Empty, untracked folders |
| Database | — |
| APIs | — |
| Agents | — |
| Tools | — |
| Security | — |
| Tests | — |
| Status | **Not implemented** (empty folders removed on 2026-12-08 (D-15)) |
| Limitations | Removed on 2026-12-08 (D-15) |

### F-97 `services/agent-runtime`, `services/workers`, `packages/agent-contracts`

| Field | Evidence |
| --- | --- |
| Purpose | Future separate services |
| Frontend | — |
| Backend | README-only placeholders; the runtime and worker live in `apps/api` (the README says so) |
| Database | — |
| APIs | — |
| Agents | — |
| Tools | — |
| Security | — |
| Tests | — |
| Status | **Not implemented** (placeholder only) |
| Limitations | README-only placeholders |

### F-98 Dependency audits, load test, penetration test

| Field | Evidence |
| --- | --- |
| Purpose | Independent security and load assurance |
| Frontend | — |
| Backend | Not run (stated in `CHECKLIST.md` §1) |
| Database | — |
| APIs | — |
| Agents | — |
| Tools | — |
| Security | — |
| Tests | — |
| Status | **Partially implemented** (see limitations) |
| Limitations | Not run |

