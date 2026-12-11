# NAIE: adaptive model routing

NAIE (NEXUS Adaptive Intelligence Engine) chooses which Gemini or Claude model runs each agent's
work. `ProviderRouter` still sends the call; NAIE decides which model it goes to. It can't grant a
tool, approve an action or change a permission.

- [How a model is chosen](naie-routing.md)
- [Deploy and roll back](../operations/naie.md)
- [Status, acceptance checks and known limitations](naie-status.md)
- [Investigation before the work began](naie-investigation.md)

## Where it sits

```mermaid
flowchart TB
    exec["Task executor<br/>one TaskRouter per task"] --> engine["Engine loop<br/>one AgentRouter per agent run"]
    engine --> analyze["Analyzer<br/>scores the task, no model call"]
    analyze --> decide["Routing engine<br/>hard filters, then score"]
    policy[("Policy, budget,<br/>past results")] --> decide
    registry["Capability registry"] --> decide
    decide --> hold["Hold the maximum cost"]
    hold --> router["ProviderRouter<br/>Claude or Gemini"]
    router -- "failed" --> failover["Failover"] --> decide
    router -- "answered" --> settle["Settle cost, record attempt"]
    settle --> evaluate["Check a final answer"]
    evaluate -- "provably broken" --> escalate["Escalate"] --> decide
    evaluate -- "fine" --> done["Runtime continues:<br/>tools, policy engine, approvals"]
```

A Supervisor and each specialist it calls are separate agent runs, so each is routed on its own.
Admin test runs go through the same path.

## Modules

All in `apps/api/app/intelligence/` unless noted.

| Module                     | Responsibility                                                                   |
| -------------------------- | -------------------------------------------------------------------------------- |
| `analyzer.py`              | Complexity, category, privacy and required capabilities, from the text and tools |
| `registry.py`              | What each model can do, its prices with source and start date, and cost          |
| `routing.py`               | Hard filters, weighted score, budget checks and the explained decision           |
| `controller.py`            | `TaskRouter` and `AgentRouter`: run, hold, settle, fail over, escalate           |
| `evaluation.py`            | Checks a final answer with code                                                  |
| `failover.py`              | Classifies failures; circuit breaker in Redis or memory                          |
| `portable.py`              | Rewrites a conversation so another model can continue it                         |
| `store.py`                 | Policy, budget holds, decisions and attempts in PostgreSQL                       |
| `services/intelligence.py` | API logic (under `apps/api/app/`)                                                |

## Data

Migrations `0021` and `0022`. All four tables have row-level security.

| Table                       | Holds                                                         | The app role can                       |
| --------------------------- | ------------------------------------------------------------- | -------------------------------------- |
| `model_routing_policies`    | Settings; at most one active per organization                 | Read, insert, update (admins)          |
| `model_routing_decisions`   | One row per choice: analysis, every candidate, scores, reason | Read, insert                           |
| `model_execution_attempts`  | One row per call: model, tokens, cost, time, failure, check   | Read, insert                           |
| `model_budget_reservations` | Money held before a call and settled after                    | Read, insert; update only to settle it |

`agent_versions.routing_mode` is `adaptive` or `fixed`. Existing versions stay `fixed`, so no
existing agent changes behavior until someone edits it. New agents from templates are `adaptive`.

Decisions and attempts store no prompt or answer text.

## Budget

1. Before a call, the most it could cost is calculated: all input, the full output allowance and
   every web search.
2. Under a PostgreSQL advisory lock for the organization, that amount is checked against the call,
   task, month and provider limits, and held.
3. After the call, the hold becomes the actual cost. If the call failed before the provider could
   bill, it is released. If that isn't clear, or usage wasn't reported, the hold stays.

A cost that can't be calculated is stored as unknown, never as zero. With a budget set, a model
with an unknown price can't be used.

## Failover and escalation

| Situation                                            | What happens                                                             |
| ---------------------------------------------------- | ------------------------------------------------------------------------ |
| Timeout, overload, rate limit or missing model       | Another eligible model, at most 2 switches a turn                        |
| Rejected key, no credit, bad request                 | The error is shown; a rejected key's provider is skipped for later tasks |
| Empty, cut-off or unparseable answer, missing fields | A stronger model answers, once by default, at most 3                     |
| Same invalid tool input twice in a row               | Escalates mid-run                                                        |
| Refusal                                              | Kept. Asking a stronger model would work around it                       |
| Agent on a fixed model                               | Neither; policy and budget still apply                                   |

Every switch goes through the hard filters again and skips models already tried, so there are no
loops. Tool results are kept, and no tool runs twice. Of two answers, the better-scored one wins.

## Events

`model.routing.started`, `.analyzed`, `.selected`, `.rejected`; `model.execution.started`,
`.completed`, `.failed`; `model.evaluation.completed`; `model.escalation.started`, `.completed`;
`model.failover.started`, `.completed`; `model.budget.reserved`, `.exceeded`, `.reconciled`.
They use the existing run timeline. Policy changes are in the audit log.

## Dashboard

**Settings → AI intelligence** (`/settings/ai-intelligence`): overview, performance, policy,
budget, models and history. Members can view; admins can edit. Every number comes from recorded
calls, and an empty history says so.
