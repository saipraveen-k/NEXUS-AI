# NEXUS AI project checklist

Last full check: **2026-12-05**, on Windows 11 with Docker Desktop (PostgreSQL 17 + pgvector,
Redis 8, Mailpit). The automated checks in §1 were run again on **2026-12-11**, except
`pnpm install --frozen-lockfile` (2026-12-05), the diagrams, and the restore drill (2026-12-08). Items left open are
either planned work or steps only the operator can do.

```mermaid
pie showData
    title Roadmap rows (docs/architecture/roadmap.md)
    "Done" : 40
    "Planned" : 9
```

## 1. Automated checks

| Check                                        | Command                                             | Result                         |
| -------------------------------------------- | --------------------------------------------------- | ------------------------------ |
| API lint                                     | `ruff check .`                                      | ✅ Passed                      |
| API formatting                               | `ruff format --check .`                             | ✅ 221 files                   |
| API types (strict)                           | `mypy`                                              | ✅ 218 files, no issues        |
| API unit tests                               | `pytest tests/unit`                                 | ✅ 272 passed                  |
| API full suite (unit + integration, real DB) | `RUN_INTEGRATION_TESTS=1 pytest`                    | ✅ 523 passed, then 1 new test |
| Web types                                    | `tsc --noEmit`                                      | ✅ Passed                      |
| Web lint                                     | `eslint src`                                        | ✅ Passed                      |
| Web tests                                    | `vitest run`                                        | ✅ 181 passed (26 files)       |
| Shared types: types and tests                | `tsc --noEmit`, `vitest run`                        | ✅ 43 passed (11 files)        |
| Web production build                         | `next build`                                        | ✅ Compiled, no warnings       |
| Repo-wide formatting (as CI runs it)         | `pnpm format:check`                                 | ✅ Passed                      |
| Lockfiles match (as CI installs)             | `uv lock --check`, `pnpm install --frozen-lockfile` | ✅ Up to date                  |
| Database at latest migration                 | `alembic current` vs `alembic heads`                | ✅ 0022 = head                 |
| Mermaid diagrams render                      | Rendered with Mermaid 11 in a browser               | ✅ 32 of 32                    |
| Restore drill                                | `scripts/backup-drill.sh` (2026-12-08)              | ✅ 4 of 4 checks, 40 tables    |

Not run: dependency vulnerability audits (`pnpm audit`, `pip-audit`), load testing, and a
penetration test.

## 2. Platform rules

These are the non-negotiable rules from the project brief, with how each was verified.

- [x] **No API keys or secrets in frontend code.** No secret names or values in `apps/web/src`
      (only help text telling admins to set `GEMINI_API_KEY` or `ANTHROPIC_API_KEY` on the server); no
      `NEXT_PUBLIC_` variables; no key-shaped strings in tracked files; only `.env.example` is
      tracked and `.env` is git-ignored.
- [x] **Every business operation is organization-scoped.** 37 tables have `organization_id`; all
      of them have row-level security (39 tables with RLS, 122 policies).
- [x] **Tenant isolation never relies on the frontend.** The tenant role `nexus_app` is not a
      superuser and has no `BYPASSRLS`. The five tables without RLS (sign-in sessions, refresh
      tokens, email tokens, two-factor secrets, `alembic_version`) have no grants for that role.
- [x] **Every consequential action has authorization checks.** 151 of 164 API routes require a
      signed-in user, plus organization membership and role where relevant. The 13 public routes
      are health checks, sign-in and password flows, the OAuth callback (single-use state) and
      the workflow webhook (secret token).
- [x] **Every external write goes through the approval gateway.** All 6 tools that act outside
      NEXUS (`gmail.send`, `outlook.send_mail`, `calendar.create_event`,
      `outlook.create_event`, `slack.post_message`, `webhook.send`) are Level 2 and always need
      an approval. 28 tools are read-only; 4 internal tools need approval unless the organization
      turns on auto-run.
- [x] **Approvals are bound to an immutable payload hash.** SHA-256 over canonical JSON; the
      payload column can't be updated; approving needs the reviewed hash; a single conditional
      update runs the action at most once.
- [x] **No unrestricted autonomous external actions.** The policy engine decides from the tool
      level, the agent version's allowlist and the organization policy; the model can't change it.
- [x] **Important agent actions are auditable.** Runs, tool calls, run events, token usage and
      approval decisions are recorded; audit entries are insert-only.
- [x] **Retrieved content is untrusted.** Documents, emails, web pages and trigger payloads reach
      the model fenced and labelled as data.
- [x] **Deterministic financial values.** Money is integer minor units; conversion uses `Decimal`
      with half-even rounding and only rates people recorded; no `float()` in money code. AI
      explains figures but doesn't produce them.
- [x] **No mock data or fabricated metrics.** No mock or sample data in the web app; empty figures
      show "—" with a reason; industry packs add no sample records.
- [x] **Honest integration status.** Unconfigured providers show what to set up; nothing claims to
      be connected when it isn't.
- [x] **Tests are only reported when actually run.** Every result in section 1 comes from this
      check.

## 3. Features

### Phase 1–2: Platform, agents and workflows

- [x] Accounts, organizations, roles (owner, admin, member, viewer), invitations
- [x] Row-level security tenant isolation and audit log
- [x] Email verification, password reset and change
- [x] Two-factor sign-in with recovery codes
- [x] Versioned agents on Claude, tool framework with action levels
- [x] Agent runtime: worker with leases, Supervisor delegation, live run timeline
- [x] Approval gateway and signed outbound webhooks
- [x] Workflows: manual, scheduled, webhook, new email or Slack message triggers

### Phase 3: Business intelligence

- [x] CRM with deals, interactions, referrals and follow-ups
- [x] Knowledge base: text, PDF and Word uploads; keyword search with citations
- [x] Finance: append-only ledger, CSV import, budgets, invoices, receivables
- [x] Multi-currency totals from recorded exchange rates
- [x] Marketing: campaigns, hash-bound content review, recorded results
- [x] Operations and Executive pages, AI briefings tied to a hashed snapshot
- [ ] Vector (semantic) search — needs an embeddings provider
- [ ] Bank feeds — needs a provider

### Phase 4: Integrations

- [x] OAuth framework: PKCE, single-use state, encrypted tokens, refresh, revoke
- [x] Google Workspace (Gmail, Calendar), Microsoft 365 (Outlook, calendar), Slack
- [x] HubSpot and QuickBooks imports, on demand or scheduled
- [ ] WhatsApp Business
- [ ] Xero; two-way CRM or accounting sync
- [ ] Posting to social networks and email platforms

### Phase 5: Enterprise

- [x] Hardening: signing-key rotation, credential re-encryption, security headers, rate limits
- [x] Plans with enforced limits and a usage card
- [x] Organization-enforced two-factor
- [x] Signed-in devices and sign-out; audit log CSV export
- [x] Industry packs for agents and workflows
- [x] Backup, restore and restore-drill scripts
- [x] Adaptive model routing ([NAIE](docs/architecture/naie-status.md)), tested with mocked models
- [x] Adaptive model routing: six small live Gemini calls passed (2026-12-11)
- [ ] Adaptive model routing verified with live Claude calls and a full agent task
- [ ] Billing through a payment provider (plans are changed by an operator command today)
- [ ] SSO (SAML/OIDC) and advanced RBAC
- [ ] Envelope encryption with a KMS

## 4. Documentation

- [x] [README](README.md) with status, architecture diagram and links
- [x] [Architecture overview](docs/architecture/overview.md), [flows](docs/architecture/flows.md)
      and [data model](docs/architecture/data-model.md), with Mermaid diagrams
- [x] [API reference](docs/api/README.md) and [security controls](docs/security/README.md)
- [x] [Development setup](docs/development/setup.md) with all settings
- [x] [Backup and restore](docs/operations/backup-and-restore.md)
- [x] [Database](database/README.md) with all 22 migrations
- [x] [Roadmap](docs/architecture/roadmap.md) matches what is built

## 5. Before going to production

These need the operator's accounts, secrets or infrastructure, so they are not done.

- [ ] Set `ENVIRONMENT=production` and generate new `JWT_SECRET` and
      `CREDENTIALS_ENCRYPTION_KEY` (the development key is refused outside development)
- [ ] Set `GEMINI_API_KEY` (paid tier for real customer data) and/or `ANTHROPIC_API_KEY` on the API
      and worker
- [ ] Check the routing policy and set `GEMINI_BILLING_TIER`
      ([adaptive routing](docs/operations/naie.md))
- [ ] Configure SMTP (`SMTP_*`, `EMAIL_FROM`) so verification and reset emails are delivered
- [ ] Set `PUBLIC_WEB_URL`, `PUBLIC_API_URL` and `CORS_ALLOWED_ORIGINS` to the real domains, behind
      HTTPS
- [ ] Register the OAuth apps you need (Google, Microsoft, Slack, HubSpot, Intuit) with the
      redirect URIs shown on the Connected Apps page
- [ ] Use managed PostgreSQL 17 with pgvector and managed Redis; connect as the non-superuser owner
      role
- [ ] Run at least one worker process; scale with more processes as needed
- [ ] Schedule `scripts/backup.sh`, copy backups off the host, and run the restore drill
      periodically
- [ ] Turn on point-in-time recovery at the database provider
- [ ] Run dependency audits and a security review of the deployed system

## 6. Local environment (2026-12-08)

- [x] PostgreSQL, Redis and Mailpit running (`pnpm infra:up`); API ready
- [x] API, web app and worker running
- [x] Email delivered over SMTP: a password-reset email arrived in Mailpit
- [x] Signed in to the web app; Overview shows live data and healthy platform status
- [x] Gemini provider added (free tier); unit-tested with recorded request/response shapes
- [x] `GEMINI_API_KEY` set; both keys pass the connection check (the Claude account has no
      credits, so Claude models fail at run time with a "credit balance" message)
- [x] Research and Sales agents moved to `gemini-3.6-flash` (version 3). `gemini-4-hydrogen` is
      listed for the key but returned "high demand" 503s on every try, so it isn't the default
- [x] Real Sales Agent task on Gemini: 3 steps, called `crm.search_contacts`, answer matched the
      database (2 contacts: one customer, one partner)
- [x] Real "Hot lead follow-up" workflow run on Gemini: both steps succeeded and the Sales Agent's
      email draft is waiting in Approvals (pending, payload hash stored)
- [x] Research Agent template now has read-only business tools (knowledge base, CRM, finance,
      marketing, executive overview) alongside Claude's web tools. On Gemini (version 4) a real
      research task used 6 steps and cited each finding; income ($860.88) and the won deal
      ($1,234.50) matched the database
- [ ] OAuth apps for Google, Microsoft, Slack, HubSpot and QuickBooks

## 7. Repository state

- [ ] **Commit the work.** The adaptive routing changes are uncommitted. Nothing was committed by
      Claude.
- [x] `.env`, `backups/` and build output are git-ignored
- [x] No `TODO` or `FIXME` markers in application code
- [x] CI (`.github/workflows/ci.yml`) runs the same checks as section 1 on every push
- [ ] Optional clean-up of development data: old browser sessions on the local test account and
      test organizations in the local database
