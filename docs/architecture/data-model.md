# Data model

All data lives in PostgreSQL 17. Tables are created by the Alembic revisions in
[`apps/api/migrations/versions`](../../apps/api/migrations/versions) (listed in the
[database README](../../database/README.md)).

Conventions:

- UUID primary keys (`gen_random_uuid()`), `created_at` and `updated_at` on every table (left out
  of the diagrams below).
- Every tenant-owned table has `organization_id` and row-level security. In the diagrams,
  `organizations` is drawn only where it helps; assume the link everywhere else.
- Money is stored as an integer `amount_minor` (cents, pence...) with a 3-letter `currency`.
- Foreign keys to `users` use `ON DELETE SET NULL` so history survives a removed account.

## Overview

```mermaid
flowchart LR
    subgraph identity["Identity and tenancy"]
        users --- memberships --- organizations
    end
    subgraph ai["Agents and runtime"]
        agents --- tasks --- agent_runs
    end
    subgraph gov["Governance"]
        approvals
        audit_logs
    end
    subgraph biz["Business data"]
        contacts
        finance_transactions
        marketing_content
        knowledge_documents
    end
    subgraph integ["Integrations"]
        integration_connections
        workflows
    end
    organizations --> ai
    organizations --> gov
    organizations --> biz
    organizations --> integ
    agent_runs --> approvals
```

## Identity and tenancy

```mermaid
erDiagram
    users ||--o{ memberships : "belongs to"
    organizations ||--o{ memberships : has
    users ||--o{ auth_sessions : "signs in with"
    auth_sessions ||--o{ auth_refresh_tokens : rotates
    users ||--o{ user_tokens : "verification and reset"
    users ||--o| user_mfa : "two-factor"
    organizations ||--o{ invitations : sends
    organizations ||--o{ audit_logs : records
    users ||--o{ audit_logs : "acted in"

    users {
        uuid id PK
        text email UK
        text password_hash
        text full_name
        bool is_active
        timestamptz email_verified_at
        timestamptz mfa_enabled_at
    }
    organizations {
        uuid id PK
        text name
        text slug UK
        jsonb settings "require_two_factor, action policy"
        text plan "free, team, business"
    }
    memberships {
        uuid id PK
        uuid organization_id FK
        uuid user_id FK
        enum role "owner, admin, member, viewer"
    }
    auth_sessions {
        uuid id PK
        uuid user_id FK
        timestamptz expires_at
        timestamptz revoked_at
        text user_agent
        text ip_address
    }
    auth_refresh_tokens {
        uuid id PK
        uuid session_id FK
        text token_hash
        timestamptz used_at
    }
    user_tokens {
        uuid id PK
        uuid user_id FK
        text purpose "verify_email, reset_password, mfa_login"
        text token_hash
        timestamptz expires_at
    }
    user_mfa {
        uuid user_id PK
        text secret_encrypted
        bigint last_step "blocks code replay"
        jsonb recovery_code_hashes
    }
    invitations {
        uuid id PK
        uuid organization_id FK
        text email
        enum role
        text token_hash
        timestamptz expires_at
    }
    audit_logs {
        uuid id PK
        uuid organization_id FK
        uuid actor_user_id FK
        text action
        text resource_type
        text resource_id
        jsonb metadata
        text request_id
    }
```

Tokens, refresh tokens and recovery codes are stored only as hashes. `audit_logs` is
insert-only for the application role.

## Agents, tasks and runs

```mermaid
erDiagram
    agents ||--|{ agent_versions : "immutable versions"
    agents ||--o{ tasks : "assigned"
    tasks ||--o{ agent_runs : "executed as"
    agent_runs ||--o{ agent_runs : "delegates to"
    agent_runs ||--o{ tool_calls : makes
    agent_runs ||--o{ run_events : "timeline"
    tasks ||--o{ tasks : "follow-up of"
    agents ||--o{ usage_records : "spends tokens"
    workflow_runs ||--o{ tasks : "one per step"
    workflows ||--o{ workflow_runs : starts

    agents {
        uuid id PK
        text name UK "per organization"
        enum agent_type
        enum status
        int current_version
    }
    agent_versions {
        uuid id PK
        uuid agent_id FK
        int version
        text instructions
        text model_id
        text effort
        jsonb tools "allowlist"
        jsonb limits "steps, timeout, tokens"
    }
    tasks {
        uuid id PK
        uuid agent_id FK
        uuid created_by_id FK
        uuid workflow_run_id FK
        int workflow_step
        enum status
        text worker_id
        timestamptz lease_expires_at
        int input_tokens
        int output_tokens
    }
    agent_runs {
        uuid id PK
        uuid task_id FK
        uuid parent_run_id FK
        uuid agent_id FK
        int agent_version
        int depth
        enum status
        int steps
    }
    tool_calls {
        uuid id PK
        uuid run_id FK
        text tool_name
        int level "0 read, 1 internal, 2 external"
        text decision "allow, require_approval, deny"
        text status
        jsonb input
        jsonb output
    }
    run_events {
        uuid id PK
        uuid run_id FK
        int seq
        text type
        text message
    }
    usage_records {
        uuid id PK
        uuid agent_id FK
        uuid user_id FK
        text source
        text model_id
        int input_tokens
        int output_tokens
    }
    workflows {
        uuid id PK
        text name
        enum status "active, paused"
        enum trigger_type "manual, schedule, event, inbox, slack"
        timestamptz next_run_at
        jsonb trigger_config
        jsonb steps
        int version
    }
    workflow_runs {
        uuid id PK
        uuid workflow_id FK
        enum status
        int current_step
        jsonb step_results
        jsonb trigger_payload "untrusted data"
        uuid run_as_user_id FK
    }
```

`usage_records` is what the monthly token limit and the usage card count.

### Model routing

See [NAIE](naie.md).

```mermaid
erDiagram
    agent_runs ||--o{ model_routing_decisions : "routed by"
    model_routing_policies ||--o{ model_routing_decisions : "applied in"
    model_routing_decisions ||--o{ model_execution_attempts : "tried"
    model_routing_decisions ||--o{ model_budget_reservations : "held"
    model_routing_decisions {
        uuid id PK
        string trigger
        numeric complexity_score
        string selected_model_id
        jsonb candidate_models
    }
    model_execution_attempts {
        uuid id PK
        string model_id
        string status
        numeric estimated_cost_usd
    }
    model_budget_reservations {
        uuid id PK
        string status
        numeric actual_usd
    }
```

## Governance

```mermaid
erDiagram
    tasks ||--o{ approvals : "requested during"
    agent_runs ||--o{ approvals : "requested by"
    agents ||--o{ approvals : "on behalf of"
    users ||--o{ approvals : decides
    tasks ||--o{ drafts : produces
    organizations ||--o{ webhook_endpoints : registers

    approvals {
        uuid id PK
        uuid task_id FK
        uuid run_id FK
        text tool_name
        int level
        jsonb payload "immutable"
        text payload_hash "SHA-256, canonical JSON"
        enum status
        timestamptz expires_at
        uuid decided_by_id FK
        jsonb execution_result
    }
    drafts {
        uuid id PK
        text kind
        text title
        text body
        text status
        uuid task_id FK
    }
    webhook_endpoints {
        uuid id PK
        text name
        text url
        text secret_encrypted
        text status
        text last_delivery_status
    }
```

## CRM and knowledge

```mermaid
erDiagram
    contacts ||--o{ deals : "has"
    contacts ||--o{ interactions : "history"
    contacts ||--o{ referrals : "partner"
    contacts ||--o{ referrals : "referred"
    contacts ||--o{ finance_invoices : "billed"
    knowledge_documents ||--|{ knowledge_chunks : "split into"

    contacts {
        uuid id PK
        text full_name
        text email
        text company
        text stage "lead, prospect, customer, former_customer, partner"
        date next_follow_up_on
        text external_source "hubspot"
        text external_id
        uuid owner_id FK
    }
    deals {
        uuid id PK
        uuid contact_id FK
        text title
        text stage
        bigint amount_minor
        char currency
        date expected_close_on
    }
    interactions {
        uuid id PK
        uuid contact_id FK
        text kind
        timestamptz occurred_at
        text summary
        bool recorded_by_agent
    }
    referrals {
        uuid id PK
        text direction "given, received"
        uuid partner_contact_id FK
        uuid referred_contact_id FK
        text status "open, contacted, converted, closed_lost"
        bigint amount_minor
    }
    knowledge_documents {
        uuid id PK
        text title
        text source_type "upload, text"
        text content_type
        text sha256
        text status "ready, failed"
        int chunk_count
    }
    knowledge_chunks {
        uuid id PK
        uuid document_id FK
        int position
        text content
        tsvector search_vector
    }
```

`interactions` is append-only history. Knowledge search is keyword search over
`search_vector`; vector search is planned.

## Finance

```mermaid
erDiagram
    finance_imports ||--o{ finance_transactions : "imported"
    finance_invoices ||--o| finance_transactions : "payment"
    contacts ||--o{ finance_invoices : "billed"

    finance_transactions {
        uuid id PK
        text kind "income, expense"
        date occurred_on
        text category
        bigint amount_minor
        char currency
        text source "manual, import, invoice, quickbooks"
        text external_id
        uuid import_id FK
        uuid invoice_id FK
        timestamptz voided_at
        text void_reason
    }
    finance_imports {
        uuid id PK
        text filename
        text sha256 UK "same file twice is refused"
        int row_count
    }
    finance_invoices {
        uuid id PK
        text number UK "per organization"
        uuid contact_id FK
        text status "draft, sent, paid, void"
        jsonb lines
        bigint subtotal_minor
        int tax_rate_bps
        bigint total_minor
        date due_date
    }
    finance_budgets {
        uuid id PK
        text category
        date month
        bigint amount_minor
        char currency
    }
    finance_exchange_rates {
        uuid id PK
        char base_currency
        char quote_currency
        numeric rate "24,10"
        date effective_on
        text source
    }
```

Transactions are append-only: the application role can insert them and set only the three void
columns. Exchange rates are unique per organization, pair and day.

## Marketing and executive

```mermaid
erDiagram
    marketing_campaigns ||--o{ marketing_content : contains
    marketing_content ||--o{ marketing_results : measured
    tasks ||--o{ marketing_content : "drafted by"
    tasks ||--o{ executive_reports : "briefing by"

    marketing_campaigns {
        uuid id PK
        text name
        text objective
        text status
        bigint budget_minor
        uuid owner_id FK
    }
    marketing_content {
        uuid id PK
        uuid campaign_id FK
        text channel
        text body
        text status
        text content_hash
        text approved_hash "approval stops matching if edited"
        timestamptz scheduled_for
    }
    marketing_results {
        uuid id PK
        uuid content_id FK
        date period_start
        date period_end
        int impressions
        int clicks
        int conversions
        text source "where the numbers came from"
    }
    executive_reports {
        uuid id PK
        date period_start
        date period_end
        jsonb facts "snapshot of measured figures"
        text facts_hash
        uuid task_id FK
    }
```

## Integrations

```mermaid
erDiagram
    organizations ||--o{ integration_connections : "one per provider"
    organizations ||--o{ integration_syncs : "import runs"
    organizations ||--o{ integration_sync_schedules : "one per provider"
    users ||--o{ integration_sync_schedules : "runs as"

    integration_connections {
        uuid id PK
        text provider "google, microsoft, slack, hubspot, quickbooks"
        text status
        text account_name
        jsonb scopes
        text access_token_encrypted
        text refresh_token_encrypted
        timestamptz expires_at
    }
    integration_syncs {
        uuid id PK
        text provider
        text status "succeeded, failed"
        jsonb params "period, scheduled"
        jsonb stats "counters"
        text error
    }
    integration_sync_schedules {
        uuid id PK
        text provider "hubspot, quickbooks"
        bool enabled
        int interval_hours "6 to 168"
        int lookback_days "1 to 90"
        timestamptz next_run_at
        text last_error
        uuid run_as_id FK
    }
```

Tokens are encrypted with `CREDENTIALS_ENCRYPTION_KEY` (Fernet, with key rotation through
`CREDENTIALS_ENCRYPTION_KEYS_OLD`). `integration_syncs` is insert-only for the application role.
