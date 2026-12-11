# NAIE: repository investigation (Phase 0)

Written 2026-12-11, before any NAIE code. Baseline at that moment: 341 API tests passing
(174 unit, 167 integration), migration head `0020`.

## How model calls work today

`worker.claim` → `executor.execute_task` → `engine.run_agent` → `engine._loop` →
`ProviderRouter.generate` → `AnthropicProvider` or `GeminiProvider`.
There is exactly one model call site in the runtime (`engine._loop`) and one outside it
(`POST /agents/{id}/test`). Delegation is a recursive `run_agent`, so routing inside `run_agent`
covers the Supervisor and every specialist separately.

## Reused as it is

| Component                                        | Role under NAIE                                                    |
| ------------------------------------------------ | ------------------------------------------------------------------ |
| `ai/router.py` ProviderRouter                    | Still dispatches a model id to its adapter                         |
| Both adapters                                    | Unchanged, apart from reporting the upstream HTTP status on errors |
| `tools/policy.py`, approvals                     | Unchanged. NAIE never sees or decides permissions                  |
| `services/plans.require_tokens`                  | Still the token limit; also checked before an escalation           |
| `usage_records`                                  | Still the token ledger                                             |
| `run_events`, `audit_logs`                       | Carry the new `model.*` events and policy changes                  |
| PostgreSQL advisory locks (`plans.require_room`) | Same technique for budget reservations                             |

## Extended

`runtime/engine.py` (routing hook, best-answer handling), `runtime/executor.py` and `worker.py`
(build the routing runtime), `runtime/recorder.py` (usage per model), `agent_versions`
(`routing_mode`), `AgentConfig`, agent form, navigation, settings (`GEMINI_BILLING_TIER`).

## New

- `apps/api/app/intelligence/`: analyzer, registry, policy, routing, budget, evaluation, failover,
  controller, store, service.
- Migration `0021`: `model_routing_policies`, `model_routing_decisions`,
  `model_execution_attempts`, `model_budget_reservations` and `agent_versions.routing_mode`.
  The fourth table is not in the request: attempts are immutable history, and a reservation has
  to change state, so the two cannot share rows.
- `GET/POST/PATCH /api/v1/ai/intelligence/*`. No collision with `/ai/catalog` or
  `/ai/provider/check`.
- Web: `/settings/ai-intelligence`. (`/intelligence/*` already means business intelligence.)

## Compatibility risks found, and the decision for each

| Risk                                                                                   | Decision                                                                                                                                     |
| -------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------- |
| Existing agent versions chose a model on purpose                                       | They stay `fixed`. An API client that omits `routing_mode` also gets `fixed`. Template agents and the web form default to `adaptive`         |
| Conversation blocks are provider-specific (Gemini thought signatures, Claude thinking) | On a model change the history is rewritten to a portable form; across providers, tool calls become plain text. Tools are not run again       |
| Adapters already retry 5xx twice                                                       | NAIE never retries the same model on 5xx; it switches                                                                                        |
| Gemini prices are `0` in the catalog                                                   | Registry holds dated list prices and a billing tier; free tier is recorded as `free_tier`, missing data as `unknown`, never as a silent zero |
| Web search and fetch run only on Claude                                                | Hard capability filter                                                                                                                       |
| Free-tier Gemini may use content for training                                          | `privacy_policy`. Planned default: `standard`. Changed to `protect_sensitive` on 2026-12-11                                                  |
| Worker has no Redis client                                                             | Circuit breaker takes Redis when available, memory otherwise, and fails open                                                                 |

## Defect found on the way

`Recorder.finish_run` writes `provider="anthropic"` on every usage record, so Gemini runs are
recorded against the wrong provider. NAIE needs this field, so it is fixed as part of the work.
