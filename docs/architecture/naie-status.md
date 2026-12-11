# NAIE status

As of 2026-12-11. **Built and tested with mocked models, plus six small live Gemini calls that all
passed. Claude, and switching between real providers, aren't verified**, so treat it as ready for a
live trial, not as proven in production.

## Acceptance checks

Tests are in `apps/api/tests`: `N` is `integration/test_naie.py` (real PostgreSQL, Redis and
worker), `A` is `integration/test_naie_api.py`, `R` and `E` are `unit/test_naie_routing.py` and
`unit/test_naie_execution.py`.

| #   | Check                              | Status                | Evidence                                                                                                              |
| --- | ---------------------------------- | --------------------- | --------------------------------------------------------------------------------------------------------------------- |
| 1   | Simple tasks use economical models | Met, mocked models    | N `test_a_simple_task_runs_on_an_economical_model`                                                                    |
| 2   | Complex tasks use strong models    | Met, mocked models    | N `test_a_complex_task_runs_on_a_strong_model`                                                                        |
| 3   | Tool compatibility                 | Met                   | R hard-filter tests; N `test_tool_permissions_and_approvals_are_unchanged`                                            |
| 4   | Privacy                            | Met                   | N `test_by_default_business_data_stays_off_the_free_tier`, `test_privacy_policy_stops_free_tier_use`; R privacy tests |
| 5   | Organization policies              | Met                   | N `test_policy_also_applies_to_fixed_agents`, `test_failover_respects_the_policy`                                     |
| 6   | Budgets                            | Met                   | N `test_an_exhausted_budget_stops_the_task_before_any_call`                                                           |
| 7   | Concurrent reservations            | Met                   | N `test_parallel_reservations_never_overspend`                                                                        |
| 8   | Escalation                         | Met, mocked models    | N `test_a_broken_answer_is_retried_once_on_a_stronger_model`                                                          |
| 9   | Failover                           | Met, mocked failures  | N `test_an_overloaded_model_fails_over`                                                                               |
| 10  | No loops                           | Met                   | N `test_escalation_stops_at_the_limit`, `test_failover_gives_up_after_two_switches`                                   |
| 11  | Tools still work                   | Met                   | Existing runtime tests                                                                                                |
| 12  | Approvals still work               | Met                   | Existing approval tests; N as in check 3                                                                              |
| 13  | Tasks still run                    | Met                   | Existing runtime and workflow tests                                                                                   |
| 14  | Usage tracking still works         | Met                   | Existing tests; N `test_plan_token_limit_still_applies`                                                               |
| 15  | Decisions recorded                 | Met                   | A `test_history_details_and_metrics_come_from_real_runs`                                                              |
| 16  | Attempts recorded                  | Met                   | As in check 15                                                                                                        |
| 17  | Dashboard uses real data           | Met                   | As in check 15; opened against the real API                                                                           |
| 18  | Tenant isolation                   | Met                   | N `test_rows_are_invisible_to_other_organizations`                                                                    |
| 19  | All automated tests pass           | Met locally           | [Checklist, section 1](../../CHECKLIST.md#1-automated-checks)                                                         |
| 20  | Build and CI pass                  | Commands pass locally | CI itself runs once the work is pushed                                                                                |

## Security checks

| Risk                                         | Control                                                                | Tested |
| -------------------------------------------- | ---------------------------------------------------------------------- | ------ |
| Reading another organization's records       | Row-level security; other organizations get 404                        | Yes    |
| Changing history                             | Decisions and attempts are insert-only; a held amount can't be changed | Yes    |
| A member changing policy                     | Admin role in the API and in the database                              | Yes    |
| Task text talking its way past the policy    | Policy and budget never come from the text                             | Yes    |
| Routing granting a tool or skipping approval | Policy engine is unchanged and runs after routing                      | Yes    |
| Confidential data on a free tier             | Privacy filter, on failover and escalation too                         | Yes    |
| Overspending through parallel work           | Advisory lock and holds                                                | Yes    |
| Leaking provider errors or prompts           | Safe messages only; no prompt or answer text in routing records        | Partly |

This is a self-review, not an independent audit.

## Known limitations

1. **Live checks cover Gemini only**: one fixed-model and five adaptive benchmark tasks, one call
   each, outside the worker. No live Claude call, failover or escalation has been made.
2. **Quality and speed ratings are judgment.** No live benchmark has been run, so no claim is made
   about NAIE's answer quality, speed or real savings.
3. **A free Gemini key alone isn't enough for business data.** By default, confidential tasks need
   Claude or a paid Gemini key. See [deploying](../operations/naie.md).
4. **Privacy detection is by pattern.** It reads the task, the last 20,000 characters of earlier
   conversation and the agent's tool list. Sensitive text in other forms can be missed.
   `no_free_tier` doesn't depend on detection.
5. **Complexity is judged from wording**, mostly English. Subtle or non-English tasks may be
   rated too low.
6. **Answer checks find only provable faults**: empty, cut off, broken JSON, missing fields, no
   sources. A fluent wrong answer passes.
7. **Costs are list-price estimates**, not invoices. Prices were checked on 2026-12-08, and
   `registry.py` must be updated by hand when they change.
8. **The free-tier setting isn't detected.** A wrong `GEMINI_BILLING_TIER` makes both cost and
   privacy wrong.
9. **Changing provider mid-run** turns earlier tool calls into text, and loses hidden reasoning.
10. **API clients** that save an agent version without `routing_mode` set it to `fixed`.
11. **Without Redis**, the circuit breaker is skipped; calls still work.

## Deliverables

| Deliverable                     | Where                                                                              |
| ------------------------------- | ---------------------------------------------------------------------------------- |
| Investigation report            | [naie-investigation.md](naie-investigation.md)                                     |
| Architecture; routing algorithm | [naie.md](naie.md); [naie-routing.md](naie-routing.md)                             |
| Migration and models            | `migrations/versions/20261217_0021_model_routing.py`, `app/models/intelligence.py` |
| Schemas and API                 | `app/schemas/intelligence.py`, `app/api/v1/routes/intelligence.py`                 |
| Routing, analyzer, registry     | `app/intelligence/routing.py`, `analyzer.py`, `registry.py`                        |
| Budget manager                  | `app/intelligence/store.py`                                                        |
| Escalation and failover         | `app/intelligence/controller.py`, `failover.py`, `evaluation.py`, `portable.py`    |
| Dashboard                       | `apps/web/src/components/intelligence/`                                            |
| Tests                           | `apps/api/tests/*/test_naie*.py`, `tests/live/`, `intelligence.test.tsx`           |
| Benchmark                       | `apps/api/benchmarks/naie/`                                                        |
| Deployment and rollback         | [operations/naie.md](../operations/naie.md)                                        |
