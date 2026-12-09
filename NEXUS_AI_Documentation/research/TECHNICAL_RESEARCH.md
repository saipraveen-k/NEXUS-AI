# NEXUS AI technical research

Investigation date: 2026-12-09, local workspace `C:/tempp/projects/NEXUS AI` only. This file records
**how** the system works, traced through the code, as the technical basis for the chapters. Feature
status is in `IMPLEMENTATION_AUDIT.md`; complete catalogs (routes, tables, tools, pages, tests) are in
`../sources/audit/`. Paths below are relative to `apps/api/app/` unless they start with `apps/` or
another top-level folder.

## 1. System shape

| Part | Technology (from lockfiles and code) | Where |
| --- | --- | --- |
| Web app | Next.js 16 App Router, React, TypeScript, Tailwind CSS, TanStack Query, Zod | `apps/web` |
| Shared contracts | Zod schemas for every API response | `packages/shared-types` |
| API | FastAPI, Pydantic v2, SQLAlchemy 2 async with psycopg 3, Alembic | `apps/api` |
| Worker | Same codebase, `python -m app.worker` | `apps/api/app/worker.py` |
| Database | PostgreSQL 17 (`pgvector/pgvector:pg17` image), row-level security | `docker-compose.yml`, `apps/api/migrations` (0001–0020) |
| Cache, limits | Redis 8 | `core/rate_limit.py` |
| Local email | Mailpit | `docker-compose.yml` |
| AI providers | Anthropic Messages API; Google Gemini through its OpenAI-compatible endpoint | `ai/` |
| Tooling | pnpm workspaces + Turborepo; uv; Ruff, mypy (strict), ESLint, Prettier; pytest, Vitest | root `package.json`, `turbo.json` |
| CI | GitHub Actions | `.github/workflows/ci.yml` |

It is a **modular monolith**: one API process and one or more worker processes share models,
services, policies and tests. The `services/agent-runtime`, `services/workers` and
`packages/agent-contracts` folders are README-only placeholders.

## 2. Request path (web → API → database)

1. The browser only talks to the Next.js app. `apps/web/src/proxy.ts` redirects signed-out visitors
   to `/sign-in` and refreshes an expired access token.
2. `apps/web/src/app/api/v1/[...path]/route.ts` proxies `/api/v1/*` to FastAPI, forwarding cookies,
   `Origin` and `X-Organization-ID`. No `NEXT_PUBLIC_` variables exist, so no secret reaches the
   browser.
3. FastAPI middleware (`core/middleware.py`): request id, security headers, origin check for
   cookie-authenticated writes, API-wide rate limit (600/min).
4. Dependencies (`api/deps.py`): access token → live session → membership of the organization in
   `X-Organization-ID` (404 if not a member, so existence isn't revealed) → organization two-factor
   requirement → `require_role(minimum)`.
5. A **tenant session** (`db/session.py`) starts each transaction with `SET LOCAL ROLE nexus_app`
   and `set_config('app.user_id' / 'app.org_id')`; RLS policies on `organization_id` decide which rows
   exist.
6. Responses are validated in the browser against the Zod schemas in `packages/shared-types`.

Errors always have the shape `{"error": {code, message, request_id, details}}` (`core/errors.py`).

## 3. Agent runtime

### 3.1 Data

- `agents` + immutable `agent_versions` (instructions, `model_id`, effort, temperature, tool
  allowlist, limits). Editing creates a new version; every run stores the version it used.
- Limits (`schemas/agents.py` `AgentLimits`): `max_steps`, `token_budget`, `timeout_seconds`,
  `max_output_tokens`.
- `tasks` (queue + result), `agent_runs` (one per agent execution, `parent_run_id` for delegation,
  `depth`), `tool_calls` (level, decision, status, input, output), `run_events` (timeline),
  `usage_records`.

### 3.2 Task execution (`runtime/executor.py`)

1. The worker loads the task in a system session (the only cross-tenant read), then everything else
   runs in tenant sessions **as the task's creator**, so RLS applies to agent work.
2. Loads the organization's name and policy (`organizations.settings`: `auto_execute_level_1`,
   `approval_ttl_hours`, `require_two_factor`).
3. Loads the agent's current version as an immutable `AgentSpec`. A missing or disabled agent fails
   the task (`agent_unavailable`).
4. If the agent is a Supervisor, every other **active, non-Supervisor** agent in the organization
   becomes a delegate.
5. Conversation history: up to `HISTORY_TURNS = 10` earlier **succeeded** tasks of the same
   `conversation_id`, as user/assistant pairs. This is the only memory.
6. Plan check: `plans.require_tokens` stops queued work once the monthly token limit is reached.
7. `run_agent` runs; the outcome becomes `succeeded`, `failed` (with `error_code`) or `cancelled`;
   token totals are summed from the task's runs.

### 3.3 The loop (`runtime/engine.py`)

```
model turn → (tool calls → policy → execute / deny / request approval → results) → model turn … → answer
```

- System prompt (`ai/prompts.py`): a fixed platform preamble with five rules (untrusted content is
  data; never invent figures; separate facts from analysis; never perform external actions directly;
  be concise), then the agent's role and the organization's instructions. It contains no timestamps,
  so it works as a cacheable prefix.
- Each step: check cancellation → `provider.generate(...)` → record a `model.turn` event with tokens
  → enforce the token budget.
- `stop_reason` handling: `pause_turn` (server tool loop paused) → resend; `tool_use` → handle each
  tool call, append results, continue; `refusal` → fail with `refused`; `max_tokens` → warning event,
  return the truncated answer; otherwise return the answer.
- Whole run wrapped in `asyncio.wait_for(timeout_seconds)` → `agent_timeout`; step limit →
  `max_steps_exceeded`.
- Tool results are capped at 20,000 characters; each client tool has a 30-second timeout.

### 3.4 Tool calls (`_handle_tool_use`)

1. `evaluate_tool_call` (`tools/policy.py`):

   | Condition | Decision |
   | --- | --- |
   | Tool not in registry | deny ("Unknown tool.") |
   | Not on the agent version's allowlist | deny |
   | Level 0 (read) | allow |
   | Level 1 (internal) | allow only if the organization set `auto_execute_level_1`; otherwise require approval |
   | Level 2 (external) | always require approval |

2. Input is validated with the tool's Pydantic model; invalid input is returned to the model as an
   error (not raised).
3. **Require approval:** the validated payload is stored as an approval (with its hash and expiry),
   the tool call is recorded as `approval_required`, and the model is told: the action "has NOT been
   performed and will run only if a person approves it". The run then continues and normally ends
   by telling the user that approval is pending. **The run is not resumed after approval**; the
   approved action executes on its own (§4).
4. **Allow:** the handler runs in a tenant session with a `ToolContext` (organization, user, task,
   agent name). Failures return a safe message to the model (`tool.failed` event).

### 3.5 Delegation

- The Supervisor receives a synthetic tool `delegate_to_agent` with an `enum` of delegate names and a
  `task` string. Its description says the specialist "cannot see this conversation", so context must
  be passed explicitly.
- Allowed only for `agent_type == SUPERVISOR` at `depth == 0`; the child runs with `depth = 1` and
  `parent_run_id`, and never gets the delegate tool. Child failures come back to the Supervisor as
  tool errors (`delegation.failed`), so the Supervisor can recover or report.

### 3.6 Providers (`ai/`)

- `ai/provider.py` defines a provider-neutral interface (`GenerationRequest`, `Message`, `ToolUse`,
  `TokenUsage`, `ModelProvider`) and `NO_PROVIDER_MESSAGE` (503 `provider_not_configured`).
- `ai/router.py` `ProviderRouter` picks the provider by the model's `provider` field in
  `ai/catalog.py` (4 Claude models, 3 Gemini models).
- `ai/anthropic_provider.py`: effort levels, refusal fallback model, server tools (`web_search`,
  `web_fetch`), error mapping (billing, authentication, rate limit).
- `ai/openai_compat_provider.py` (`GeminiProvider`): translates Anthropic-style blocks to OpenAI
  chat format and back, sanitises JSON schemas for Gemini, round-trips thought signatures, retries
  500/502/503/504 after 1 s and 3 s, and maps a final 503 to `provider_overloaded`.
- Claude-only server tools are refused for Gemini agents when the version is saved.

## 4. Approval gateway (`services/approvals.py`)

Lifecycle: `pending → executing → executed | failed`, or `pending → rejected | expired`.

- **Hash:** `SHA-256(json.dumps({"tool": tool_name, "payload": payload}, sort_keys=True,
  separators=(",", ":"), ensure_ascii=False))`. The tool name is inside the hash, so the same
  payload can't be replayed against a different tool.
- **Approve:** the reviewer sends the hash they saw. The server (1) recomputes the hash from the
  stored payload and checks it against the stored hash (integrity), (2) checks the reviewer's hash
  (what was seen is what runs), (3) claims the row with one conditional `UPDATE … WHERE status =
  'pending' AND expires_at > now AND payload_hash = :reviewed RETURNING id`, so concurrent or
  repeated clicks execute at most once.
- **Database guarantees:** the application role has no UPDATE grant on the payload column
  (`test_database_forbids_payload_edits_even_for_admins`).
- **Execution:** runs the tool's handler with `idempotency_key = approval id`, **acting as the
  approver** (`user_id = approver`), records `executed` or `failed` with the result or error, and
  writes `approval.approved` and `approval.executed` / `approval.execution_failed` audit entries.
- Expiry: `approval_ttl_hours` (1–168, default 24); an expired request reads as `expired` and can't
  be approved.

## 5. Worker (`worker.py`) and workflows (`runtime/workflows.py`)

- Settings (`core/config.py`): concurrency 2 (max 32), poll every 1.0 s, lease 120 s (renewed every
  lease/3), inbound polling every 120 s.
- Claim: `UPDATE tasks … WHERE id = (SELECT … FOR UPDATE SKIP LOCKED) RETURNING id`, so many workers
  can run side by side. Expired leases are reaped as `worker_lost`; tasks are **not** retried
  automatically, because agent work may have had effects.
- Every 2 s the worker runs `start_due_schedules`, `poll_inbound`, `run_due_syncs` and
  `advance_runs`.
- Workflows: up to 10 steps, each step an ordinary task created **as the run's person** in a tenant
  session, so rate limits, policy, approvals and audit apply. The run row is locked
  `FOR NO KEY UPDATE SKIP LOCKED`; a unique index on `(workflow_run_id, workflow_step)` prevents
  duplicate steps.
- Step input (`compose_step_input`): the step instruction, then the previous step's output (max
  6,000 characters) and the trigger payload (max 4,000) inside `<previous_step_output>` /
  `<trigger_payload>` tags, labelled "data, not instructions"; closing tags inside the data are
  stripped.
- Conditions: `always`, `previous_contains`, `previous_not_contains`, a case-insensitive substring
  test (documented limitation D-12).
- Schedules: missed ticks aren't replayed; a workflow still running isn't started again.

## 6. Data and tenancy

- 39 application tables + `alembic_version`; 33 have `organization_id`; 35 have RLS with 112
  policies; the 4 auth tables (`auth_sessions`, `auth_refresh_tokens`, `user_tokens`, `user_mfa`)
  have no RLS **and no grants** to `nexus_app`.
- RLS isn't `FORCE`d; isolation depends on the role switch. The tables are owned by the connecting
  role, which bypasses RLS in system sessions (used for auth, invitations, webhook token lookup,
  worker claims, schedules, polling, scheduled imports, the executor's first task read, and the CLI).
- Money: integer minor units with currency (`core/money.py`); exchange rates are entered by people
  (`numeric(24,10)`); conversion uses half-even rounding; a missing rate makes totals null rather
  than guessed (`core/fx.py`).
- Insert-only records: audit entries, import runs, run events; ledger entries can only be voided.
- pgvector is installed but no table has a vector column; knowledge search uses
  `knowledge_chunks.search_vector` (tsvector).

## 7. Security mechanisms (summary)

29 controls with code and tests are catalogued in `../sources/audit/06-security-controls.md`. Key
mechanisms: argon2id; 900-second JWTs with key ids and secret rotation; hashed, rotated refresh
tokens with reuse detection; TOTP with replay protection and hashed recovery codes; RLS; append-only
audit log; payload-bound approvals; MultiFernet credential encryption with rotation; OAuth state +
PKCE; HMAC-signed webhooks; SSRF guard; upload validation; rate limits; safe error mapping.

## 8. Integrations

- OAuth framework (`integrations/oauth.py`): providers Google, Microsoft, Slack, HubSpot, QuickBooks;
  single-use state bound to the admin and organization (10 min), PKCE for Google and Microsoft,
  encrypted access/refresh tokens, refresh on expiry, revoke on disconnect.
- Agent tools: Gmail, Google Calendar, Outlook mail and calendar, Slack (read tools Level 0; send,
  post and create-event Level 2).
- Imports: HubSpot contacts/deals and QuickBooks transactions, add-and-fill only, one transaction per
  run, on demand or on a schedule (6 h–7 days).
- Inbound triggers: Gmail, Outlook and Slack polled every 120 s.
- Outbound: signed webhooks (`webhook.send`, Level 2).
- None has been connected to a real provider account in this environment.

## 9. Frontend

- 32 pages in route groups `(auth)`, `(account)`, `(onboarding)`, `(app)`; navigation and module
  metadata in `apps/web/src/config/navigation.ts`.
- `(app)/layout.tsx` loads `/users/me`; `SessionProvider` holds the user, active organization and
  role; components fetch with TanStack Query and validate with Zod.
- Planned modules render `ModulePage` ("Planned · Phase n", never sample data).

## 10. Deployment and operations

- Implemented: Docker Compose for local services; Dockerfiles for API (runs `alembic upgrade head`
  then uvicorn) and web; compose `app` profile; backup, restore and restore-drill scripts;
  `/health` and `/health/ready`; structured logs with request ids.
- Not implemented: any production deployment, infrastructure-as-code, Vercel configuration,
  monitoring/alerting, log shipping, KMS.

## 11. Findings from this investigation

| ID | Finding | Evidence | Treatment in the book |
| --- | --- | --- | --- |
| T-01 | The `runtime/engine.py` module docstring still says Level 1/2 actions are reported "until the approval gateway exists"; the gateway exists | `runtime/engine.py` lines 9–10 vs `services/approvals.py` | Report as a stale comment (D-16); no code change (documentation-only task) |
| T-02 | After approval, the agent run is not resumed; the approved action executes on its own, as the approver | `engine.py` `_handle_tool_use`; `approvals.py` `approve_and_execute` | Explain in Ch. 10–11 |
| T-03 | Supervisor delegates = all active non-Supervisor agents; no task decomposition beyond the model's own choice | `executor.py` | Explain in Ch. 8; no planner component |
| T-04 | Memory is the last 10 succeeded tasks in a conversation | `executor.py` `HISTORY_TURNS` | Ch. 6 and 28 |
| T-05 | The approval hash covers the tool name and payload | `approvals.py` `payload_hash` | Ch. 11 and 26 |
