# Security

This document separates controls that are **implemented and tested** from controls that are
**planned**. Do not rely on a planned control.

## Implemented

### Identity and sessions (Task 002)

| Control                 | Implementation                                                                                                                     | Tested by                                                                    |
| ----------------------- | ---------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------- |
| Password hashing        | argon2id (argon2-cffi defaults: t=3, m=64 MiB, p=4); transparent rehash on login                                                   | `test_security.py`, `test_password_is_stored_as_argon2_hash`                 |
| Password policy         | 12–128 characters, not blank; enforced by API (Pydantic) and mirrored in the UI                                                    | `test_password_policy_*`, `auth.test.ts`                                     |
| Access tokens           | HS256 JWT, 15 min, explicit algorithm allowlist (rejects `none`), required `iss`/`aud`/`typ`/`exp` claims                          | `test_security.py` (expired, tampered, foreign secret, alg none, wrong type) |
| Server-side sessions    | Every access token is bound to an `auth_sessions` row checked on **every** request, so revocation is immediate                     | `test_logout_revokes_session_server_side`                                    |
| Refresh tokens          | 384-bit random, stored as SHA-256 only, rotated on every use, absolute 30-day lifetime                                             | `test_refresh_rotates_and_detects_reuse`                                     |
| Refresh reuse detection | Presenting an already-used refresh token revokes the whole session and writes an audit event                                       | same                                                                         |
| Token transport         | httpOnly, SameSite=Lax cookies; `Secure` outside development and test; never in response bodies or JS                              | `test_register_sets_httponly_cookies…`                                       |
| CSRF                    | SameSite=Lax, **plus** unsafe requests must carry an allowlisted `Origin` if they send one or present auth cookies                 | `test_cookie_authenticated_write_requires_trusted_origin`, unit tests        |
| Credential stuffing     | Redis fixed-window limits per email (10/15 min) and per IP (30/15 min); registration 10/hour/IP; **fails closed** if Redis is down | `test_login_rate_limited_per_email`                                          |
| Account enumeration     | Identical error and equalised timing (dummy argon2 verify) for unknown email and wrong password                                    | `test_login_errors_are_generic`                                              |
| Open redirects          | Post-sign-in `next` accepts only same-site relative paths                                                                          | `safe-redirect.test.ts`, `sign-in-form.test.tsx`                             |
| Secret hygiene          | `JWT_SECRET` required (≥ 32 chars); placeholder values rejected in staging and production                                          | `test_placeholder_jwt_secret_rejected_in_production`                         |

Duplicate-email registration returns 409. That reveals whether an address is registered, a
deliberate usability trade-off. It is rate limited per IP. Revisit when email verification lands.

### Tenant isolation (Task 002)

Isolation is enforced three times, so a single bug cannot leak data across organizations:

1. **API membership check.** Every organization-scoped request resolves the caller's membership
   and returns **404** (not 403) for organizations they don't belong to, so other tenants'
   existence is never confirmed.
2. **RBAC.** Built-in roles (`owner > admin > member > viewer`). For example, only admins and
   owners can rename an organization or read the audit log.
3. **PostgreSQL row-level security.** Request transactions run `SET LOCAL ROLE nexus_app` with
   `app.user_id` and `app.org_id` set. Policies on `users`, `organizations`, `memberships` and
   `audit_logs` decide visibility. The context is re-applied on every transaction begin, so it
   survives commits.

| Property                                                               | Tested by                                                                                     |
| ---------------------------------------------------------------------- | --------------------------------------------------------------------------------------------- |
| Cross-tenant GET/PATCH/members/audit log → 404, no data in error text  | `test_cross_tenant_access_returns_404`, `test_cross_tenant_audit_log_access_denied`           |
| RLS hides other tenants even with an explicit `WHERE id = <other org>` | `test_rls_scopes_every_tenant_table`                                                          |
| No user context → zero rows in every tenant table                      | `test_rls_without_user_context_sees_nothing`                                                  |
| Cannot update another org or self-grant ownership via SQL              | `test_rls_blocks_cross_tenant_writes`                                                         |
| Audit log is append-only for the app role (no UPDATE/DELETE grant)     | `test_audit_log_is_append_only_for_app_role`                                                  |
| App role cannot read sessions or refresh-token hashes                  | `test_app_role_cannot_read_credentials_or_sessions`                                           |
| Member cannot administer; admin can, and the change is audited         | `test_rbac_member_reads_but_cannot_administer`, `test_admin_can_rename_and_change_is_audited` |

Only one narrow path bypasses RLS: the **system session**, used for sign-up, sign-in, refresh,
sign-out and access-token validation, where no tenant context exists yet. It lives in
`app/services/auth.py` and `app/api/deps.py:get_principal`.

**Database roles in production.** Run migrations and the API as a _non-superuser_ role that owns
the tables (so the system path works). Migration `0002` grants that role membership in
`nexus_app`. Never use a superuser or a `BYPASSRLS` role for the API.

### Audit logging (Task 002)

`audit_logs` records `auth.registered`, `auth.login`, `auth.login_failed`, `auth.logout`,
`auth.refresh_token_reuse_detected`, `organization.created` and `organization.updated`, with actor,
IP, user agent and request ID. Entries are written in the same transaction as the action, so an
action can't commit without its audit entry. Organization admins can read their organization's
entries in **Governance → Audit Logs**.

### Agent runtime (Task 004)

| Control                         | Implementation                                                                                                                                                             | Tested by                                                               |
| ------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------- |
| Policy on every tool call       | The runtime calls the policy engine before each client tool. Off-allowlist tools are denied; Level 1/2 actions are **never executed** and are reported as needing approval | `test_tool_outside_allowlist_is_denied`, `test_action_policy`           |
| Schema validation of tool input | Tool input is validated against the tool's model before execution; invalid input is returned to the model as an error                                                      | `engine.py`                                                             |
| Bounded runs                    | Per-run step limit, token budget and wall-clock timeout from the agent version; per-tool 30 s timeout                                                                      | `test_step_limit_stops_runaway_agents`, `test_token_budget_is_enforced` |
| Bounded delegation              | Only a Supervisor at depth 0 can delegate, only to active agents in the same organization; delegated agents cannot delegate                                                | `test_supervisor_delegates_to_specialist`                               |
| Cancellation                    | Checked before every model turn; queued tasks never start                                                                                                                  | `test_cancelling_*`                                                     |
| Worker identity                 | The worker acts **as the task's creator** in tenant sessions, so RLS applies to agent execution. Its only RLS-bypassing operations are claiming tasks and lease handling   | `test_tasks_and_runs_are_isolated`                                      |
| Tamper-resistant history        | Only the task's creator (or the worker acting for them) can write runs, tool calls and events; events are append-only                                                      | `test_other_members_cannot_write_execution_records`                     |
| No silent retries               | A crashed worker's task is marked `worker_lost`, not retried automatically; retry is an explicit user action                                                               | `test_expired_leases_are_reaped`                                        |
| Spend control                   | Task submission is limited per organization per hour; it is refused while Claude is unconfigured                                                                           | `test_submission_rules`                                                 |
| Untrusted tool output           | Tool results and delegated answers are returned to the model as data under the platform rule that such content cannot change instructions                                  | `prompts.py`                                                            |

### Agents and model access (Task 003)

| Control                         | Implementation                                                                                                                                                                                                     | Tested by                                                                                                                              |
| ------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------- |
| Server-side model credentials   | `ANTHROPIC_API_KEY` is read only by the API; the browser never sees it. Without it, runs return 503 `provider_not_configured`, and nothing is simulated                                                            | `test_test_run_without_claude_key_is_honest`, `agents.test.tsx`                                                                        |
| Non-overridable platform rules  | Every agent's system prompt starts with a fixed preamble: retrieved content is untrusted data, no fabrication, facts vs suggestions, no external actions without approval. Organization instructions come after it | `test_system_prompt_puts_platform_rules_before_org_instructions`, `test_test_run_calls_provider_with_platform_rules_and_records_usage` |
| Tool allowlists                 | An agent may use only tools on its version's allowlist; unknown tools are rejected at configuration time                                                                                                           | `test_invalid_configs_rejected`, `test_action_policy`                                                                                  |
| Action levels                   | Policy engine: Level 0 read → allow if allowlisted; Level 1 internal → approval unless the org enables auto-run; Level 2 external → always approval. Decided by the backend, never by the model                    | `test_action_policy`                                                                                                                   |
| Immutable configuration history | `agent_versions` is insert-only for the app role; agents cannot be deleted through the app (disable instead)                                                                                                       | `test_rls_makes_versions_immutable_and_scoped`                                                                                         |
| Tenant isolation for agents     | RLS: rows visible only for the selected organization **and** to its members; writes require admin                                                                                                                  | `test_agents_are_isolated_between_organizations`, `test_members_can_view_but_not_configure_or_run`                                     |
| Spend control                   | Test runs: admins only, per-organization hourly limit (Redis), per-agent timeout and output-token limit                                                                                                            | `test_test_runs_are_rate_limited_per_org`                                                                                              |
| Output handling                 | Model output is rendered as plain text, never as HTML                                                                                                                                                              | `agents.test.tsx`                                                                                                                      |
| Audit without content leakage   | `agent.test_run` records model, tokens and latency, not prompt or output text                                                                                                                                      | `test_test_run_calls_provider_with_platform_rules_and_records_usage`                                                                   |
| Provider error hygiene          | SDK errors map to safe messages; upstream error text is logged, never returned                                                                                                                                     | `test_errors_map_to_safe_messages`                                                                                                     |

### Platform (Task 001)

| Control                        | Where                                                                                                                                                                                         |
| ------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| No secrets in frontend code    | Browser calls a same-origin proxy; `API_INTERNAL_URL` is server-only                                                                                                                          |
| Proxy allowlists               | `apps/web/src/app/api/v1/[...path]/route.ts`: explicit request/response header allowlists; only `nexus_access`/`nexus_refresh` cookies forwarded; traversal and unsafe path segments rejected |
| Security headers               | `nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`                                                                                                                   |
| No internals in errors         | Generic 500 envelope; health failures report exception type only                                                                                                                              |
| Log-injection-safe request IDs | Caller IDs accepted only if `[A-Za-z0-9._-]{8,128}`                                                                                                                                           |
| CORS allowlist                 | `CORS_ALLOWED_ORIGINS`                                                                                                                                                                        |
| API docs off in production     | `/api/docs` and OpenAPI return 404 when `ENVIRONMENT=production`                                                                                                                              |
| Local ports bound to loopback  | Compose publishes services on `127.0.0.1` only                                                                                                                                                |
| Non-root containers            | API and web images run as an unprivileged `nexus` user                                                                                                                                        |

## Planned

- Email verification, password reset, invitations, MFA, SSO (Phases 1 and 5)
- Approval gateway: Level 0/1/2 action policy; Level 2 needs explicit approval bound to a SHA-256
  hash of the canonical payload, with expiry and idempotent execution (Phase 1)
- Prompt-injection defences: retrieved documents, pages and emails are untrusted data and can never
  change policies or tool permissions (Phase 1 onward)
- Encrypted integration credentials (envelope encryption) and key rotation (Phase 4)
- General API rate limiting beyond authentication (Phase 2)
- JWT signing-key rotation (multiple active keys with `kid`) (Phase 5)
- Secure uploads: type sniffing, size limits, isolated storage (Phase 3)
- Backup and recovery: managed PostgreSQL PITR and documented restore drills (Phase 5)

## Reporting

Until a security contact is published, report issues privately to the repository owners. Do not
open public issues for vulnerabilities.
