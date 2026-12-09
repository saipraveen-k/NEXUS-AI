# Reliability and Operations

Agent work fails in more ways than ordinary web requests: models time out, providers run out of capacity or credit, tools fail, workers crash mid-run. This chapter describes how NEXUS AI behaves under failure, what an operator can observe, and what is missing for reliable production operation. No load test or availability measurement exists; everything here is from the code and its tests.

## Failure handling by component

Table: How each component fails and recovers

| Component | Failure | Behaviour | Where |
| --- | --- | --- | --- |
| Worker process | Crash or kill during a run | Lease (default 120 s) stops being renewed; `reap_expired_leases` fails the task as `worker_lost`; **no automatic retry** | `worker.py` |
| Worker process | `SIGTERM` / `SIGINT` | Stops claiming, **drains** in-flight tasks (`worker.draining`), then exits | `worker.py` |
| Model call | Timeout, overload, 5xx | Gemini: two retries after 1 s and 3 s on 500/502/503/504; Anthropic SDK: two retries; then a mapped `provider_*` failure | `ai/*_provider.py` |
| Model call | Billing, authentication, bad request | Immediate mapped failure (`provider_billing`, `provider_auth`, `provider_bad_request`) with a safe message | `ai/*_provider.py` |
| Agent run | Too many steps, tokens or time | `max_steps_exceeded`, `token_budget_exceeded`, `agent_timeout` | `runtime/engine.py` |
| Tool | Exception or 30-second timeout | Recorded as failed, returned to the model as an error; the run continues | `runtime/engine.py` |
| Approval execution | Provider error | Approval marked `failed` with the error (≤ 500 characters), audited | `services/approvals.py` |
| Approval execution | Process crash after claim | Approval left in `executing` — **no recovery** (risk R-2) | `services/approvals.py` |
| Workflow step | Task failed | Run fails; later steps not created | `runtime/workflows.py` |
| Schedule | Worker down at due time | Runs once when the worker returns; missed ticks not replayed | `runtime/workflows.py` |
| Inbound polling | Provider error | `poll_error` stored and shown; cursor not advanced; nothing skipped | `runtime/inbound.py` |
| Database | Connection dropped | `pool_pre_ping` discards dead connections (pool 10 + 10 overflow) | `db/session.py` |
| Redis | Unavailable | Readiness reports it; rate-limited routes cannot count | `services/health.py` |

The guiding principle, stated in the worker's header, is that **agent work is never retried silently**: "agent work may have had effects, so retrying is the user's decision." This trades availability for safety and is right for actions that touch customers; it does mean a provider outage leaves failed tasks to be retried by hand.

## Observability

Table: What an operator can observe today

| Signal | Source | Notes |
| --- | --- | --- |
| Structured logs | structlog, JSON output in production | Request ids, worker events (`worker.draining`, claims, reaps); no central collection configured |
| Health | `/api/v1/health` (liveness) and readiness with PostgreSQL, pgvector and Redis status, latency and version | Used by the Docker health check and the dashboard |
| Business-level health | Operations page (Chapter 19): queue waits, stalled tasks, failure rates, late schedules, approval backlog, with rule-based findings | Per organization; viewer-readable |
| Run detail | Command Center timelines; `run_events`, `tool_calls`, `usage_records` | Per task |
| Usage and cost | Activity and Usage pages; monthly token totals per plan | Estimated cost at list prices |
| Audit | `audit_logs` with request ids | Security and governance events |

> **Analysis.** The business-level observability is unusually good for a project at this stage: the Operations module turns database records into findings such as "Tasks stopped reporting progress" or "*Workflow* missed its scheduled run", each with evidence. The *infrastructure*-level observability is minimal: there are no metrics endpoint (Prometheus or OpenTelemetry), no distributed traces across API, worker and providers, no alerting, and no log aggregation. An operator would learn of a dead worker from the Operations page or from users, not from an alert.

## Capacity

There are no measured throughput or latency figures, and the book does not invent any. The design suggests the following, all to be confirmed by load testing:

- **Worker throughput** is bounded by model latency, not CPU: each slot (`WORKER_CONCURRENCY`, default 2 per process) holds one run; a run of six model turns at several seconds each occupies a slot for tens of seconds. Throughput scales by adding worker processes.
- **Database load** per run is modest — a few dozen small inserts (events, tool calls, usage) plus tool queries — but every timeline poll from the Command Center (every 1.5 s per open task) is a read.
- **Provider rate limits** are likely the first external bottleneck, especially on free tiers [E47].
- **Polling** of inbound triggers costs one provider call per workflow every 120 s, regardless of traffic.

## Proposed reliability improvements

Table: Proposed reliability improvements (none implemented)

| Improvement | Why | Effort |
| --- | --- | --- |
| Reaper for approvals stuck in `executing` (mark `failed` after a timeout; idempotency keys make a manual retry safe for most connectors) | Closes risk R-2 | Small |
| Automatic retry of failed tasks **only** when the run made no Level 1/2 tool calls | Recovers from provider outages without risk of duplicate actions | Small |
| Metrics and traces (OpenTelemetry) for API, worker, provider calls and queue depth | Alerting and capacity planning | Medium |
| Alerts on critical Operations findings (email or Slack) | Operators learn of failures first | Small |
| Server-sent events for timelines | Fewer polling requests | Medium |
| Provider fallback across vendors (e.g. Gemini → Claude) for read-only runs | Availability during one provider's outage | Medium |
| Circuit breaker per provider | Fail fast during outages, protect quotas | Small |
| Load and soak tests; published service-level objectives | Evidence for capacity and availability claims | Medium |
| Partitioning or archiving of `run_events` | Keeps the largest table manageable over time | Medium |

## Status

Table: Reliability status

| Aspect | Status |
| --- | --- |
| Leases, reaping, graceful draining, no silent retries | Implemented and verified (runtime tests) |
| Provider retries and safe error mapping | Implemented and verified (unit tests; live provider errors observed) |
| Business-level operations monitoring | Implemented and verified |
| Health checks | Implemented and verified |
| Metrics, tracing, alerting, log aggregation | Not implemented |
| Load testing, SLOs | Not done |
| Stuck-approval recovery | Not implemented |
