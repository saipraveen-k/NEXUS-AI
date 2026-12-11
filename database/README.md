# Database

- **Engine:** PostgreSQL 17 with pgvector (`pgvector/pgvector:pg17` locally).
- **Migrations:** Alembic, in [`apps/api/migrations`](../apps/api/migrations), next to the
  SQLAlchemy models they track. Run `pnpm db:migrate`.
- **Conventions:** UUID primary keys (`gen_random_uuid()`), `created_at`/`updated_at` timestamps,
  `organization_id` on every tenant-owned table, RLS policies on tenant tables, and deterministic
  constraint names (`app/db/base.py`).
- **Diagrams:** see the [data model](../docs/architecture/data-model.md).

## Roles

```mermaid
flowchart LR
    owner["Owner role<br/>(migrations, API connection)"] -->|"SET LOCAL ROLE"| app["nexus_app<br/>tenant role, RLS applies"]
    owner -->|"system sessions only:<br/>auth, finding due work"| tables[("Tables")]
    app -->|"policies on organization_id"| tables
```

The application never connects as a superuser or a `BYPASSRLS` role in production.

## Migrations

| Revision | Description                                                                          |
| -------- | ------------------------------------------------------------------------------------ |
| `0001`   | Enable `vector` and `pgcrypto` extensions                                            |
| `0002`   | Users, organizations, memberships, sessions, audit log and row-level security        |
| `0003`   | Agent registry: agents, immutable agent versions, usage records                      |
| `0004`   | Task execution: tasks, agent runs, tool calls, run events                            |
| `0005`   | Approval gateway, outbound webhooks, internal drafts, organization action policy     |
| `0006`   | Organization invitations                                                             |
| `0007`   | Workflows and workflow runs (manual, schedule and event triggers)                    |
| `0008`   | CRM (contacts, deals, interactions, referrals) and the knowledge base                |
| `0009`   | Finance: ledger transactions, CSV imports, monthly budgets, invoices                 |
| `0010`   | Marketing: campaigns, content with hash-bound review, recorded results               |
| `0011`   | Executive briefings with the exact facts they were written from                      |
| `0012`   | OAuth integration connections (Google Workspace, Slack)                              |
| `0013`   | HubSpot and QuickBooks imports (`integration_syncs`, external ids)                   |
| `0014`   | Microsoft 365 provider                                                               |
| `0015`   | Email verification and password reset tokens                                         |
| `0016`   | Workflows triggered by new email (Gmail, Outlook) or Slack messages                  |
| `0017`   | Two-factor sign-in with an authenticator app                                         |
| `0018`   | Plans: `organizations.plan` (free, team or business; existing organizations on free) |
| `0019`   | Exchange rates recorded by people, used to convert finance totals                    |
| `0020`   | Scheduled HubSpot and QuickBooks imports                                             |
| `0021`   | Adaptive model routing: policies, decisions, attempts, budget holds                  |
| `0022`   | Routing policies protect sensitive tasks by default                                  |

## Backups

See [backup and restore](../docs/operations/backup-and-restore.md).
