# Appendix B — Database Table Catalog

This catalog lists every table of the NEXUS AI database as read from the running development database (migration head `0020`) and matched to the SQLAlchemy models. Chapter 22 explains the data model, the row-level security policies and the database roles.

_Generated from the code on 2026-12-08. Base commit `9728c4e feat: Integrate Google Gemini AI provider and update related components` plus the uncommitted working tree._

Read from the live development database (PostgreSQL 17.12, migration head `0020`) with `pg_class`, `pg_policies`, `pg_indexes`, `pg_constraint` and `information_schema`, and matched to SQLAlchemy models and the migration that created each table.

- Tables: **39** application tables plus `alembic_version`
- Row-level security enabled: **35** tables; policies: **112**; `FORCE ROW LEVEL SECURITY`: none (see the RLS note below)
- Tables with `organization_id`: **33**
- Extensions: `plpgsql`, `pgcrypto 1.3`, `vector 0.8.7` (installed, **no `vector` column exists**; knowledge search uses a `tsvector` column `knowledge_chunks.search_vector`)

**RLS note.** The connection role `nexus` is a superuser and owns the tables. Tenant sessions run `SET LOCAL ROLE nexus_app` (not a superuser, no `BYPASSRLS`) and set `app.user_id` / `app.org_id` per transaction (`apps/api/app/db/session.py`), so RLS applies to them without `FORCE`. System sessions keep the superuser role and bypass RLS; their uses are listed in `06-security-controls.md`.

Table: Database

| Table                        | Created in | Model                           | Columns | RLS    | Policies | `organization_id` | Indexes | FKs |
| ---------------------------- | ---------- | ------------------------------- | ------- | ------ | -------- | ----------------- | ------- | --- |
| `agent_runs`                 | 0004       | `app/models/task.py:86`         | 22      | yes    | 3        | yes               | 2       | 4   |
| `agent_versions`             | 0003       | `app/models/agent.py:50`        | 14      | yes    | 2        | yes               | 2       | 3   |
| `agents`                     | 0003       | `app/models/agent.py:30`        | 11      | yes    | 3        | yes               | 3       | 2   |
| `alembic_version`            | —          | `—`                             | 1       | **no** | 0        | no                | 1       | 0   |
| `approvals`                  | 0005       | `app/models/governance.py:41`   | 24      | yes    | 3        | yes               | 2       | 6   |
| `audit_logs`                 | 0002       | `app/models/audit_log.py:18`    | 11      | yes    | 2        | yes               | 2       | 2   |
| `auth_refresh_tokens`        | 0002       | `app/models/auth_session.py:30` | 6       | **no** | 0        | no                | 3       | 1   |
| `auth_sessions`              | 0002       | `app/models/auth_session.py:14` | 9       | **no** | 0        | no                | 2       | 1   |
| `contacts`                   | 0008       | `app/models/crm.py:59`          | 17      | yes    | 4        | yes               | 5       | 3   |
| `deals`                      | 0008       | `app/models/crm.py:83`          | 16      | yes    | 4        | yes               | 4       | 4   |
| `drafts`                     | 0005       | `app/models/governance.py:98`   | 11      | yes    | 3        | yes               | 2       | 3   |
| `executive_reports`          | 0011       | `app/models/executive.py:15`    | 10      | yes    | 3        | yes               | 2       | 3   |
| `finance_budgets`            | 0009       | `app/models/finance.py:80`      | 9       | yes    | 4        | yes               | 2       | 2   |
| `finance_exchange_rates`     | 0019       | `app/models/finance.py:122`     | 9       | yes    | 3        | yes               | 3       | 2   |
| `finance_imports`            | 0009       | `app/models/finance.py:34`      | 7       | yes    | 2        | yes               | 2       | 2   |
| `finance_invoices`           | 0009       | `app/models/finance.py:95`      | 19      | yes    | 4        | yes               | 3       | 3   |
| `finance_transactions`       | 0009       | `app/models/finance.py:48`      | 18      | yes    | 3        | yes               | 4       | 5   |
| `integration_connections`    | 0012       | `app/models/integration.py:26`  | 14      | yes    | 4        | yes               | 2       | 2   |
| `integration_sync_schedules` | 0020       | `app/models/integration.py:74`  | 12      | yes    | 4        | yes               | 3       | 2   |
| `integration_syncs`          | 0013       | `app/models/integration.py:52`  | 10      | yes    | 2        | yes               | 2       | 2   |
| `interactions`               | 0008       | `app/models/crm.py:107`         | 10      | yes    | 3        | yes               | 2       | 4   |
| `invitations`                | 0006       | `app/models/invitation.py:14`   | 11      | yes    | 3        | yes               | 3       | 3   |
| `knowledge_chunks`           | 0008       | `app/models/knowledge.py:42`    | 6       | yes    | 4        | yes               | 4       | 2   |
| `knowledge_documents`        | 0008       | `app/models/knowledge.py:20`    | 14      | yes    | 4        | yes               | 2       | 2   |
| `marketing_campaigns`        | 0010       | `app/models/marketing.py:54`    | 13      | yes    | 4        | yes               | 2       | 3   |
| `marketing_content`          | 0010       | `app/models/marketing.py:73`    | 20      | yes    | 5        | yes               | 3       | 5   |
| `marketing_results`          | 0010       | `app/models/marketing.py:103`   | 14      | yes    | 3        | yes               | 2       | 3   |
| `memberships`                | 0002       | `app/models/organization.py:54` | 6       | yes    | 4        | yes               | 3       | 2   |
| `organizations`              | 0002       | `app/models/organization.py:40` | 8       | yes    | 4        | no                | 2       | 1   |
| `referrals`                  | 0008       | `app/models/crm.py:126`         | 14      | yes    | 4        | yes               | 2       | 4   |
| `run_events`                 | 0004       | `app/models/task.py:142`        | 9       | yes    | 2        | yes               | 3       | 3   |
| `tasks`                      | 0004       | `app/models/task.py:46`         | 23      | yes    | 3        | yes               | 5       | 5   |
| `tool_calls`                 | 0004       | `app/models/task.py:119`        | 13      | yes    | 3        | yes               | 2       | 3   |
| `usage_records`              | 0003       | `app/models/agent.py:74`        | 13      | yes    | 2        | yes               | 2       | 3   |
| `user_mfa`                   | 0017       | `app/models/auth_session.py:64` | 6       | **no** | 0        | no                | 1       | 1   |
| `user_tokens`                | 0015       | `app/models/auth_session.py:47` | 7       | **no** | 0        | no                | 3       | 1   |
| `users`                      | 0002       | `app/models/user.py:12`         | 10      | yes    | 1        | no                | 2       | 0   |
| `webhook_endpoints`          | 0005       | `app/models/governance.py:78`   | 12      | yes    | 3        | yes               | 3       | 2   |
| `workflow_runs`              | 0007       | `app/models/workflow.py:73`     | 20      | yes    | 3        | yes               | 3       | 4   |
| `workflows`                  | 0007       | `app/models/workflow.py:42`     | 19      | yes    | 4        | yes               | 5       | 3   |

## Migrations

Table: Database — Migrations

| #    | File                                                                              | Purpose                                                                                     |
| ---- | --------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------- |
| 0001 | `apps/api/migrations/versions/20261201_0001_enable_extensions.py`                 | Enable required PostgreSQL extensions.                                                      |
| 0002 | `apps/api/migrations/versions/20261202_0002_identity_and_tenancy.py`              | Identity, organizations, sessions, audit log, and row-level security.                       |
| 0003 | `apps/api/migrations/versions/20261202_0003_agent_registry.py`                    | Agent registry: agents, immutable agent versions, usage records, with RLS.                  |
| 0004 | `apps/api/migrations/versions/20261202_0004_task_execution.py`                    | Task execution: tasks, agent runs, tool calls and run events, with RLS.                     |
| 0005 | `apps/api/migrations/versions/20261202_0005_approval_gateway.py`                  | Approval gateway, outbound webhooks, internal drafts and organization policy.               |
| 0006 | `apps/api/migrations/versions/20261202_0006_invitations.py`                       | Organization invitations.                                                                   |
| 0007 | `apps/api/migrations/versions/20261202_0007_workflows.py`                         | Workflows: saved multi-step agent procedures with manual, schedule and event triggers.      |
| 0008 | `apps/api/migrations/versions/20261204_0008_crm_and_knowledge.py`                 | CRM (contacts, deals, interactions, referrals) and the knowledge base.                      |
| 0009 | `apps/api/migrations/versions/20261205_0009_finance.py`                           | Finance: ledger transactions, CSV imports, monthly budgets and invoices.                    |
| 0010 | `apps/api/migrations/versions/20261206_0010_marketing.py`                         | Marketing: campaigns, content with hash-bound review approvals, and recorded results.       |
| 0011 | `apps/api/migrations/versions/20261207_0011_executive.py`                         | Executive: saved briefings with the exact facts they were written from.                     |
| 0012 | `apps/api/migrations/versions/20261208_0012_integration_connections.py`           | Integrations: OAuth connections (Google Workspace, Slack).                                  |
| 0013 | `apps/api/migrations/versions/20261209_0013_crm_accounting_import.py`             | Integrations: HubSpot and QuickBooks imports.                                               |
| 0014 | `apps/api/migrations/versions/20261210_0014_microsoft_365.py`                     | Integrations: Microsoft 365 (Outlook mail and calendar).                                    |
| 0015 | `apps/api/migrations/versions/20261211_0015_email_verification_password_reset.py` | Email verification and password reset.                                                      |
| 0016 | `apps/api/migrations/versions/20261212_0016_inbound_triggers.py`                  | Workflows triggered by new email (Gmail, Outlook) or Slack messages.                        |
| 0017 | `apps/api/migrations/versions/20261213_0017_two_factor.py`                        | Two-factor sign-in with an authenticator app.                                               |
| 0018 | `apps/api/migrations/versions/20261214_0018_plans.py`                             | Plans: `organizations.plan` (free, team or business; existing organizations start on free). |
| 0019 | `apps/api/migrations/versions/20261215_0019_exchange_rates.py`                    | Exchange rates recorded by people, used to convert finance totals into one currency.        |
| 0020 | `apps/api/migrations/versions/20261216_0020_sync_schedules.py`                    | Scheduled HubSpot and QuickBooks imports.                                                   |

Note: the date prefixes in migration file names (2026-12-01 to 2026-12-16) are ordering labels; some are later than the audit date.
