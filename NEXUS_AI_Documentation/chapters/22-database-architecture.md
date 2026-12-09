# Database Architecture

PostgreSQL is not just storage in NEXUS AI; it is part of the security design. Tenant isolation, role checks, append-only records and hash-bound approvals are enforced **in the database**, so that a bug in the application layer cannot silently undo them. This chapter describes the schema, the row-level-security model, and the database-level guarantees, and closes with the data-model diagrams for each domain.

## At a glance

> **Internal evidence.** Read from the live development database (PostgreSQL 17.12, migration head `0020`) on 2026-12-08 with `pg_class`, `pg_policies`, `pg_indexes`, `pg_constraint` and `information_schema` (`sources/audit/03-database.md`):
> - **39** application tables plus `alembic_version`;
> - row-level security enabled on **35** tables, with **112** policies;
> - **33** tables carry an `organization_id`;
> - extensions `plpgsql`, `pgcrypto 1.3` and `vector 0.8.7` (installed, but no `vector` column exists).

![Data model overview: the domains of the schema — identity and tenancy, agents and execution, governance, workflows, CRM and knowledge, finance, marketing and executive, integrations — and how they connect through organizations, users, tasks and contacts. Source: `docs/architecture/data-model.md` (overview), rendered unchanged.](../diagrams/svg/repo-data-model-overview.svg "Data model overview")

Table: Schema domains and their tables (full catalog in Appendix B)

| Domain | Tables | Migration |
| --- | --- | --- |
| Identity and tenancy | `users`, `organizations`, `memberships`, `auth_sessions`, `auth_refresh_tokens`, `user_tokens`, `user_mfa`, `invitations`, `audit_logs` | 0002, 0006, 0015, 0017 |
| Agents | `agents`, `agent_versions`, `usage_records` | 0003 |
| Execution | `tasks`, `agent_runs`, `tool_calls`, `run_events` | 0004 |
| Governance | `approvals`, `drafts`, `webhook_endpoints` | 0005 |
| Workflows | `workflows`, `workflow_runs` | 0007, 0016 |
| CRM and knowledge | `contacts`, `deals`, `interactions`, `referrals`, `knowledge_documents`, `knowledge_chunks` | 0008 |
| Finance | `finance_transactions`, `finance_imports`, `finance_budgets`, `finance_invoices`, `finance_exchange_rates` | 0009, 0019 |
| Marketing and executive | `marketing_campaigns`, `marketing_content`, `marketing_results`, `executive_reports` | 0010, 0011 |
| Integrations | `integration_connections`, `integration_syncs`, `integration_sync_schedules` | 0012–0014, 0020 |

## Migrations

The schema is built by **20 Alembic migrations** (`apps/api/migrations/versions/`), each one a coherent step: extensions (0001); identity, tenancy and RLS (0002); agent registry (0003); task execution (0004); approval gateway (0005); invitations (0006); workflows (0007); CRM and knowledge (0008); finance (0009); marketing (0010); executive (0011); integration connections (0012); HubSpot and QuickBooks imports (0013); Microsoft 365 (0014); email verification and password reset (0015); inbound triggers (0016); two-factor (0017); plans (0018); exchange rates (0019); sync schedules (0020). Every migration has a `downgrade`. The date prefixes in the file names (2026-12-01 to 2026-12-16) are ordering labels, not deployment dates.

Each migration that creates a tenant table also creates its RLS policies and grants in the same step, so a table never exists without its protection.

## Tenant isolation with row-level security

![Database roles: the connection role `nexus` owns the tables and is used by system sessions; tenant sessions switch with `SET LOCAL ROLE nexus_app`, a non-login role without `BYPASSRLS`, and set `app.user_id` and `app.org_id` for the transaction; RLS policies on 35 tables read those settings through SECURITY DEFINER helper functions. Source: `docs/architecture/database-roles.md`, rendered unchanged.](../diagrams/svg/repo-database-roles.svg "Database roles")

The mechanism has four parts.

**1. Two kinds of session** (`db/session.py`). A *tenant session* begins every transaction with:

```sql
SET LOCAL ROLE nexus_app;
SELECT set_config('app.user_id', :user_id, true),
       set_config('app.org_id',  :org_id,  true);
```

`SET LOCAL` and the `true` argument make both apply to the current transaction only, and the session re-applies them on every transaction start, so the context survives commits and cannot leak between requests sharing a pooled connection. A *system session* keeps the connecting role and bypasses RLS; its uses are listed and limited (authentication, invitation acceptance, webhook token lookup, the worker's cross-organization jobs, loading a task before running it as its creator, and the operator CLI). **Agent work always runs in tenant sessions.**

**2. A restricted application role.** `nexus_app` is created `NOLOGIN`, is not a superuser and has no `BYPASSRLS`, so RLS always applies to it. It receives only the grants it needs — for example only `SELECT` and `INSERT` on `audit_logs`, and **no grants at all** on the four credential tables (`auth_sessions`, `auth_refresh_tokens`, `user_tokens`, `user_mfa`), which therefore need no RLS (`test_app_role_cannot_read_credentials_or_sessions`).

**3. Helper functions.** Migration 0002 defines `app_current_user_id()`, `app_current_org_id()`, `app_role_rank()`, `app_user_org_ids()`, `app_has_org_role(org, min_role)` and `app_org_has_members(org)`. The membership helpers are `SECURITY DEFINER`, so they can read `memberships` without recursing into that table's own RLS policy.

**4. Policies per operation.** Policies are written per command, typically:

```sql
-- the expressions used by migration 0008 (CRM and knowledge)
TENANT = organization_id = app_current_org_id()
         AND organization_id IN (SELECT app_user_org_ids())
MEMBER = TENANT AND app_has_org_role(organization_id, 'member')
ADMIN  = TENANT AND app_has_org_role(organization_id, 'admin')

CREATE POLICY contacts_select ON contacts FOR SELECT TO nexus_app USING (TENANT);
CREATE POLICY contacts_insert ON contacts FOR INSERT TO nexus_app WITH CHECK (MEMBER);
CREATE POLICY contacts_update ON contacts FOR UPDATE TO nexus_app USING (MEMBER) WITH CHECK (MEMBER);
CREATE POLICY contacts_delete ON contacts FOR DELETE TO nexus_app USING (ADMIN);
```

A row is visible only if it belongs to the organization selected for this transaction **and** the person is a member of it; writes need the member role; deletes need admin. The policy therefore checks both the requested organization and the membership

— so the role rules of Chapter 21 hold even if an API route forgot a check. Cross-tenant access returns **404**, not 403, so the existence of another organization's record is not revealed (`test_cross_tenant_access_returns_404`; 16 tests in `test_tenancy.py`).

> **Analysis.** This design follows the PostgreSQL documentation and AWS's prescriptive guidance for pooled multi-tenancy [E112][E114]: a non-owner role without `BYPASSRLS`, the tenant set with transaction-local settings, and both `USING` and `WITH CHECK` clauses. One point deserves attention in a production deployment: the tables are owned by `nexus`, a superuser in the development setup, and `FORCE ROW LEVEL SECURITY` is not set. That is safe *because* tenant sessions switch role, but it means any code path that uses a system session is trusted completely. The list of such paths is short and documented, and is the first thing a security review should re-check (Chapter 24).

## Guarantees enforced by the database

Table: Business rules enforced in SQL rather than only in Python

| Guarantee | Mechanism | Test |
| --- | --- | --- |
| Approval payloads cannot be edited | Column-level grant: `nexus_app` may update only status, decision and execution columns, never `payload` or `payload_hash` | `test_database_forbids_payload_edits_even_for_admins` |
| Marketing approval is for exact content | Check constraint `approved_hash = content_hash` for approved/scheduled/published | `test_database_refuses_approval_for_changed_content` |
| Audit log is append-only | `nexus_app` has only `SELECT, INSERT` on `audit_logs` | `test_audit_log_is_append_only_for_app_role` |
| CRM interactions cannot be edited | Update policy dropped and `UPDATE` revoked from `nexus_app` | `test_interactions_are_append_only` |
| One task per workflow step | Unique index `(workflow_run_id, workflow_step)` | `test_run_chains_steps_with_conditions` |
| One section per position | Unique `(document_id, position)` on `knowledge_chunks` | `test_knowledge_documents_and_search` |
| Currency codes, non-negative budgets, valid dates | Check constraints such as `currency ~ '^[A-Z]{3}$'` | finance and marketing tests |
| Full-text vector in step with text | Generated column `to_tsvector('english', content)` | knowledge tests |
| Concurrent plan-limit checks serialised | `pg_advisory_xact_lock(hashtext(key))` | `test_limits_are_enforced_on_create` |
| Work claimed once | `FOR UPDATE SKIP LOCKED` on tasks; `FOR NO KEY UPDATE SKIP LOCKED` on workflow runs | runtime and workflow tests |

## Data types and conventions

- **Primary keys** are UUIDs generated by the application; `created_at`/`updated_at` are `timestamptz`.
- **Money** is `BIGINT` minor units plus a `CHAR(3)`-style currency; exchange rates are `NUMERIC(24,10)`.
- **Enumerations** are PostgreSQL enum types (for example `contact_stage`, `deal_stage`, `approval_status`), so invalid values are rejected by the database.
- **Flexible data** — tool inputs and outputs, run-event data, workflow steps, invoice lines, executive facts, organization settings — is `JSONB`.
- **Hashes** are hex SHA-256 strings, often with a check constraint on their format.
- **Foreign keys** use `CASCADE` where children have no meaning alone (deal → contact), `SET NULL` for authorship references (so deleting a user keeps history), and `RESTRICT` where deletion must be prevented (an invoice's contact).

## Indexing

Indexes follow the queries: every tenant table has an index leading with `organization_id`; work queues are indexed by status and time; `knowledge_chunks.search_vector` has a GIN index; foreign keys used in joins are indexed. Index counts per table are listed in Appendix B. No query-plan analysis under load has been done (Chapter 35).

## Domain data models

The following diagrams are rendered unchanged from `docs/architecture/data-model.md` in the repository. Wide diagrams are placed on landscape pages.

![Identity and tenancy: users, organizations, memberships with roles, sessions and refresh tokens, email-link tokens, two-factor secrets, invitations and the audit log. Source: `docs/architecture/data-model.md`.](../diagrams/svg/repo-data-model-identity-and-tenancy.svg "Data model — identity and tenancy")

![Agents, tasks and runs: agents and their immutable versions, usage records, tasks, agent runs (with parent runs for delegation), tool calls and run events, and workflows with their runs. Source: `docs/architecture/data-model.md`.](../diagrams/svg/repo-data-model-agents-tasks-and-runs.svg "Data model — agents, tasks and runs")

![Governance: approvals with payload, hash, status and expiry; drafts; outbound webhook endpoints. Source: `docs/architecture/data-model.md`.](../diagrams/svg/repo-data-model-governance.svg "Data model — governance")

![CRM and knowledge: contacts, deals, interactions and referrals; knowledge documents and their sections. Source: `docs/architecture/data-model.md`.](../diagrams/svg/repo-data-model-crm-and-knowledge.svg "Data model — CRM and knowledge")

![Finance: transactions, imports, budgets, invoices and exchange rates. Source: `docs/architecture/data-model.md`.](../diagrams/svg/repo-data-model-finance.svg "Data model — finance")

![Marketing and executive: campaigns, content and results; executive reports with their fact snapshots. Source: `docs/architecture/data-model.md`.](../diagrams/svg/repo-data-model-marketing-and-executive.svg "Data model — marketing and executive")

![Integrations: OAuth connections with encrypted credentials, import runs and import schedules. Source: `docs/architecture/data-model.md`.](../diagrams/svg/repo-data-model-integrations.svg "Data model — integrations")

## Backup and restore

The repository includes `scripts/backup.sh`, `scripts/restore.sh` and `scripts/backup-drill.sh`, documented in `docs/operations/backup-and-restore.md`. The drill restores a backup into a scratch database and checks it.

> **Internal evidence.** The last recorded drill, on 2026-12-08, passed 4 of 4 checks and restored 40 tables (39 application tables plus `alembic_version`). Point-in-time recovery, off-site backup storage and retention policies depend on the hosting environment and are not configured (Chapter 34).

## Status

Table: Database capabilities and their status

| Capability | Status |
| --- | --- |
| 20 reversible migrations; 39 tables | Implemented and verified (live database) |
| Row-level security on 35 tables with 112 policies | Implemented and verified (16 tenancy tests) |
| Database-enforced approvals, append-only logs, hash-bound content | Implemented and verified |
| Backup and restore scripts with drill | Implemented and verified (drill on 2026-12-08) |
| `FORCE ROW LEVEL SECURITY`, non-superuser table owner in production | Proposed future enhancement (deployment hardening) |
| Vector columns for semantic search | Not implemented (extension installed only) |
| Read replicas, partitioning of event tables | Proposed future enhancement |
