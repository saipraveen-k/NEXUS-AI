# Request and agent flows

Sequence and state diagrams for the main paths through NEXUS AI. For the components themselves,
see the [architecture overview](overview.md). Endpoint details are in the
[API reference](../api/README.md).

## Sign-in with two-factor

```mermaid
sequenceDiagram
    autonumber
    actor P as Person
    participant W as Web app
    participant A as API
    participant DB as PostgreSQL
    participant R as Redis

    P->>W: Email and password
    W->>A: POST /auth/login
    A->>R: Rate limit check (per address and IP)
    A->>DB: Verify password hash
    alt Two-factor is off
        A->>DB: Create session and refresh token
        A-->>W: 200 user, sets httpOnly cookies
    else Two-factor is on
        A->>DB: Store a 5-minute challenge
        A-->>W: 200 mfa_required, challenge_token (no cookies)
        P->>W: 6-digit code or recovery code
        W->>A: POST /auth/login/mfa
        A->>DB: Check code, reject replays, at most 5 tries
        A->>DB: Create session, audit auth.login
        A-->>W: 200 user, sets cookies
    end
    W->>A: GET /users/me
    A-->>W: Memberships, including require_two_factor per organization
```

Refresh tokens rotate on every use. Reusing an old one revokes the whole session. Changing or
resetting the password cancels half-finished two-factor sign-ins.

## Running a task

```mermaid
sequenceDiagram
    autonumber
    actor P as Person
    participant A as API
    participant DB as PostgreSQL
    participant Wk as Worker
    participant C as Model (Claude or Gemini)

    P->>A: POST /tasks (agent_id, input)
    A->>DB: Check role, rate limit, monthly token limit
    A->>DB: Insert task (queued), audit
    A-->>P: 201 task
    loop Every poll interval
        Wk->>DB: Claim a queued task FOR UPDATE SKIP LOCKED, set lease
    end
    Wk->>DB: Load agent version, delegates, conversation history
    loop Until done or max_steps
        Wk->>C: Model turn with allowed tools
        C-->>Wk: Text and tool calls
        Wk->>Wk: Policy decision for each tool call
        Wk->>DB: Record tool call, run events, token usage
    end
    Wk->>DB: Task succeeded or failed
    P->>A: GET /tasks/{id}/timeline (polled while active)
    A-->>P: Run events
```

The worker runs every database step in a tenant session as the person who created the task, so
row-level security applies to agents exactly as it does to people.

## Tool policy decision

```mermaid
flowchart TD
    call["Model asks to call a tool"] --> known{"Tool exists?"}
    known -- no --> deny1["Deny: unknown tool"]
    known -- yes --> allowed{"On this agent<br/>version's allowlist?"}
    allowed -- no --> deny2["Deny: not allowlisted"]
    allowed -- yes --> level{"Action level"}
    level -- "0: read" --> run["Run now"]
    level -- "1: internal" --> auto{"Organization enabled<br/>auto-run for Level 1?"}
    auto -- yes --> run
    auto -- no --> appr["Create approval<br/>and tell the model it is pending"]
    level -- "2: external" --> appr
```

## Approval gateway

An approval stores the exact tool input and its SHA-256 hash over canonical JSON. The payload
column can't be updated by the application role.

```mermaid
sequenceDiagram
    autonumber
    participant Wk as Worker (agent run)
    participant DB as PostgreSQL
    actor Ad as Admin
    participant A as API
    participant T as Tool (Gmail, Slack, webhook...)

    Wk->>DB: Insert approval (payload, payload_hash, expires_at)
    Ad->>A: GET /approvals/{id}
    A-->>Ad: Payload, hash, who asked and why
    Ad->>A: POST /approvals/{id}/approve with the reviewed payload_hash
    A->>A: Recompute hash from stored payload
    alt Hash differs, expired, or already decided
        A-->>Ad: 409, nothing executed
    else Matches
        A->>DB: UPDATE status pending to executing (single conditional update)
        A->>T: Execute with the approval id as idempotency key
        T-->>A: Result or error
        A->>DB: executed or failed, audit approval.executed
        A-->>Ad: Approval with outcome
    end
```

```mermaid
stateDiagram-v2
    [*] --> pending
    pending --> executing: approved with matching hash
    pending --> rejected: admin rejects
    pending --> expired: past expires_at
    executing --> executed: tool succeeded
    executing --> failed: tool failed
    rejected --> [*]
    expired --> [*]
    executed --> [*]
    failed --> [*]
```

The conditional update means two admins clicking at once, or a retried request, still execute
the action at most once.

## Task lifecycle

```mermaid
stateDiagram-v2
    [*] --> queued: POST /tasks or workflow step
    queued --> running: worker claims it
    queued --> cancelled: person cancels
    running --> succeeded
    running --> failed: error, refusal, token limit,<br/>max steps or lost lease
    running --> cancelled: person cancels
    succeeded --> [*]
    failed --> [*]
    cancelled --> [*]
```

Retrying a failed or cancelled task (`POST /tasks/{id}/retry`) creates a new queued task; the
original keeps its status and timeline.

## Workflow runs

```mermaid
sequenceDiagram
    autonumber
    participant Trg as Trigger
    participant Wk as Worker tick
    participant DB as PostgreSQL

    alt Manual
        Trg->>DB: POST /workflows/{id}/runs creates a run
    else Incoming webhook
        Trg->>DB: POST /hooks/workflows/{token} creates a run
    else Schedule
        Wk->>DB: Find active workflows with next_run_at due
        Wk->>DB: Start a run unless one is still running
    else New email or Slack message
        Wk->>Wk: Poll the connected inbox or channel since the cursor
        Wk->>DB: Start a run with the message as untrusted trigger data
    end
    loop advance_runs
        Wk->>DB: Lock running run FOR NO KEY UPDATE SKIP LOCKED
        alt Current step's task finished
            Wk->>Wk: Evaluate next steps' conditions on its output
            Wk->>DB: Queue the next step as a task, or finish the run
        else Still running
            Wk->>Wk: Leave it
        end
    end
```

Each step is an ordinary task created as the run's person, so plan limits, tool policy, approvals
and the audit log all apply. A unique index on `(workflow_run_id, workflow_step)` prevents
duplicate steps.

## Connecting an integration (OAuth)

```mermaid
sequenceDiagram
    autonumber
    actor Ad as Admin
    participant W as Web app
    participant A as API
    participant Pr as Provider
    participant DB as PostgreSQL

    Ad->>W: Connect
    W->>A: POST /integrations/{provider}/connect
    A->>DB: Store single-use state and PKCE verifier
    A-->>W: Authorization URL
    W->>Pr: Redirect, person grants access
    Pr->>A: GET /integrations/oauth/{provider}/callback?code&state
    A->>DB: Consume state (single use)
    A->>Pr: Exchange code with PKCE verifier
    Pr-->>A: Access and refresh tokens
    A->>DB: Store tokens encrypted, audit integration.connected
    A-->>W: Redirect to Connected Apps
```

If a provider isn't configured, the connection status says so and lists the settings and
redirect URI to register. Nothing pretends to be connected.

## HubSpot and QuickBooks imports

```mermaid
sequenceDiagram
    autonumber
    participant S as Admin or schedule
    participant A as API or worker
    participant Pr as HubSpot or QuickBooks
    participant DB as PostgreSQL

    alt Run now
        S->>A: POST /integrations/{provider}/sync
    else Scheduled
        A->>DB: Claim due schedules SKIP LOCKED, move next_run_at forward
        A->>DB: Re-check run-as admin: active, still admin, two-factor if required
        alt No longer qualifies
            A->>DB: Disable schedule, record reason in last_error
        end
    end
    A->>Pr: Fetch records (refreshing tokens if needed)
    A->>DB: One transaction: add new records, fill empty fields only
    alt Provider error
        A->>DB: Roll back, record run as failed with the reason
    else Success
        A->>DB: Record run as succeeded with counters, audit
    end
```

Imports never overwrite NEXUS values. QuickBooks transactions are imported once each; voided or
changed ones are reported, not edited, because the ledger is append-only.

## Exchange-rate conversion

```mermaid
flowchart TD
    summary["GET /finance/summary<br/>?report_currency=EUR"] --> per["Exact per-currency totals<br/>(always returned)"]
    per --> each{"For each other currency:<br/>a recorded rate on or before<br/>the period end?"}
    each -- "yes, direct or inverse" --> conv["Convert in minor units<br/>with half-even rounding"]
    each -- no --> miss["Add to missing"]
    conv --> done{"Any missing?"}
    miss --> done
    done -- no --> total["converted totals, rates used"]
    done -- yes --> none["Totals null, complete false,<br/>missing listed"]
```

Rates are entered by admins. NEXUS doesn't fetch or estimate them.

## Plan limit check

```mermaid
sequenceDiagram
    participant Svc as Service (create agent, invite, upload...)
    participant DB as PostgreSQL

    Svc->>DB: pg_advisory_xact_lock(organization, resource)
    Svc->>DB: Read plan, count existing records
    alt Count + adding > limit
        Svc-->>Svc: 403 plan_limit_reached
    else Room left
        Svc->>DB: Insert, commit (releases the lock)
    end
```

The transaction-scoped lock stops two concurrent requests from both taking the last slot.
