# Limitations and Risks

This chapter collects, in one place, everything this book found that is missing, incomplete, inconsistent or risky. Some items were found by the implementation audit and corrected in the repository's documentation on 2026-12-08; others were found while writing this book and are reported here **without changes to the code**, since the documentation project was not allowed to modify application source. Each item names its evidence so that it can be checked and resolved.

## Overall position

> **Analysis.** NEXUS AI is a well-engineered **pre-production** system. Its core — multi-tenant data, agent runtime, policy engine, approval gateway, business modules — is implemented and tested. It has not been deployed, has no users, has not been load-tested or independently security-tested, and has run only a handful of live agent tasks on one provider's free tier. It must not be described as production-ready, and none of its quality claims about agent behaviour is backed by measurement yet.

## Product limitations

Table: Capability limitations

| # | Limitation | Evidence | Consequence |
| --- | --- | --- | --- |
| L-01 | No deployment, no staging, no infrastructure-as-code | Chapter 34; F-95 | Nothing can be offered to customers yet |
| L-02 | OAuth integrations never connected to real providers | F-71–F-76, F-80 | Behaviour against real APIs (quotas, edge cases) unknown |
| L-03 | No live Claude run (account without credits on 2026-12-08); Claude-only web search and fetch untested live | F-14, F-23 | The default Anthropic path is verified only by tests |
| L-04 | Only Research and Sales agents run live; Supervisor delegation never observed live; the Compliance Agent template has **no tools** | Chapters 7–8; audit B-04 | Quality of most agents and of orchestration is unmeasured |
| L-05 | No long-term memory; only the last 10 succeeded turns of a conversation | F-25; T-04 | Agents do not learn across conversations |
| L-06 | Keyword search only; pgvector installed but unused | F-57; D-06 | Paraphrased questions may miss relevant documents |
| L-07 | Form-based workflow builder; no branching, loops or parallel steps; substring conditions | F-47; D-12 | Complex automations need several workflows; conditions on model text are fragile |
| L-08 | No in-place editing of a pending action; a reviewer must reject and ask again | Chapter 27 | Friction for approvers |
| L-09 | No billing, payment provider or self-service plan changes | F-83 | Cannot charge customers |
| L-10 | No SSO, SCIM or custom roles | F-12 | Larger customers may require them |
| L-11 | Gemini models priced at $0 in the catalog, so usage pages under-report cost on a paid Gemini key | D-13 | Cost displays are wrong for paid Gemini use |
| L-12 | Invitations are not emailed; the admin shares the link | T-09 | Minor onboarding friction |
| L-13 | No posting to social networks or email platforms; results entered by hand | F-64 | By design; limits marketing automation |
| L-14 | No OCR; scanned PDFs are refused | Chapter 16 | Some documents cannot be used |
| L-15 | No notification preferences or alerts | F-90; Chapter 35 | People must check pages to learn of pending approvals or failures |

## Code-level findings reported by this book

These are small inconsistencies found while writing; none changes behaviour, and none was fixed, because the documentation project did not modify application source.

Table: Findings in code and comments

| # | Finding | Location | Suggested fix |
| --- | --- | --- | --- |
| T-01 | The engine's module docstring says Level 1/2 actions are reported "until the approval gateway exists"; the gateway exists | `apps/api/app/runtime/engine.py`, docstring | Update the comment |
| T-02 | After approval, the agent run is not resumed; the approved action executes on its own, as the approver | `engine.py` `_handle_tool_use`; `approvals.py` | Document clearly (done in Chapter 11); optionally notify the original conversation |
| T-03 | Supervisor delegates are all active non-Supervisor agents; no planner | `runtime/executor.py` | Document (Chapter 8) |
| T-06 | The Supervisor template says "Delegation to other agents arrives with the agent runtime"; delegation already exists | `apps/api/app/agents/templates.py` | Update the template note |
| T-07 | The dashboard setup checklist's "Connect business tools" step is always "not started", contrary to the component's own rule that every step reflects live state | `apps/web/src/components/dashboard/setup-checklist.tsx` | Derive the state from connected integrations |
| T-08 | The finance service's docstring says nothing is "converted between currencies", but summaries can be converted with recorded exchange rates | `apps/api/app/services/finance.py`, docstring | Update the comment |
| T-10 | No separation of duties: an admin may approve a Level 2 action requested by a task they submitted | `apps/api/app/services/approvals.py` | Optional organization setting requiring a different approver |

(T-04, T-05 and T-09 are recorded in the tables above and in Chapters 11 and 21; they describe behaviour rather than defects.)

## Technical debt

Table: Technical debt

| # | Item | Why it matters | Suggested direction |
| --- | --- | --- | --- |
| TD-01 | **Schema drift risk:** Zod schemas in `packages/shared-types` and Pydantic models in the API are maintained by hand in parallel | A field changed on one side breaks the other; runtime validation makes drift visible but not impossible | Generate TypeScript schemas from the OpenAPI document |
| TD-02 | Placeholder folders `packages/agent-contracts`, `services/agent-runtime`, `services/workers` contain only READMEs | Confusing for new developers | Remove or populate (F-97) |
| TD-03 | Operations thresholds are code constants | Organizations cannot tune them | Organization settings |
| TD-04 | No test coverage measurement | Untested areas are unknown | Add coverage to CI |
| TD-05 | No browser end-to-end tests | UI regressions across pages are possible | Add Playwright tests for key flows |
| TD-06 | Migration file names carry dates later than the audit (ordering labels) | May mislead readers | Keep (renaming breaks databases); document (D-11) |
| TD-07 | At audit time, 13 changed files were uncommitted. **Resolved:** they were committed on 2026-12-08 as `191d821`, and the application source described in this book matches that commit | Without this, the book would describe a state that is not in version control | Resolved — keep the book's base commit recorded (Appendix A) |

## Documentation discrepancies (resolved)

The audit compared the repository's documentation with the code and found fifteen discrepancies (D-01 to D-15), mostly wording from before Gemini support was added. **All were corrected in the repository's documentation on 2026-12-08** at the owner's request, without behaviour changes, except D-11 (migration dates, deliberately unchanged). They are summarised here for completeness.

Table: Documentation discrepancies found and resolved on 2026-12-08

| ID | Discrepancy | Resolution |
| --- | --- | --- |
| D-01 | README said agents need an Anthropic key | Now names Gemini or Claude |
| D-02 | Architecture overview and flows named only the Claude provider | "Provider router (Claude, Gemini)" |
| D-03 | Security doc said tasks are refused while Claude is unconfigured | "While no AI provider is configured" |
| D-04 | Infrastructure commands omitted Mailpit | Mailpit documented |
| D-05 | Session docstring said system sessions are used only by authentication | Docstring lists every system-session use |
| D-06 | "PostgreSQL with pgvector" implied vector search | States search is full-text; pgvector for planned semantic search |
| D-07 | Checklist figures out of date | Re-run and updated |
| D-08 | API reference missing 12 routes | Rows added |
| D-09 | Research page labelled "Phase 1" | "Planned · Phase 3", pointing to the Research Agent |
| D-10 | "Billing" navigation item showed usage | Renamed "Plan & Usage" |
| D-11 | Migration dates after the audit date | Unchanged (would break databases) |
| D-12 | "Conditions" implied semantic gating | Substring matching documented in schema, API reference and editor hint |
| D-13 | Usage page implied accurate Gemini cost | Note that Gemini is counted at $0 |
| D-14 | Infrastructure README mentioned object storage | Removed; states nothing is deployed |
| D-15 | Empty `infrastructure/deployment` and `infrastructure/docker` folders | Removed |

## Risks

Table: Risk register

| # | Risk | Likelihood | Impact | Mitigation |
| --- | --- | --- | --- | --- |
| R-1 | Customer data processed by AI providers under their terms; free-tier data may be used to improve Google's products [E48] | High if free tier used | High | Paid tiers only; show the tier; data-processing agreements |
| R-2 | Approval stuck in `executing` after a crash | Low | Medium | Reaper with timeout; idempotency keys make manual retry safe for most connectors |
| R-3 | Superuser table owner without `FORCE ROW LEVEL SECURITY` | Low | Very high | Non-owner app role in production; FORCE RLS; review system-session paths |
| R-4 | DNS-rebinding window in the SSRF guard | Low | High | Pin resolved addresses |
| R-5 | Event webhooks authenticate the URL only | Medium | Low–medium | Optional HMAC signatures on inbound hooks |
| R-6 | Root keys in environment variables | Medium | High | KMS / secret manager (F-89) |
| R-7 | No independent security, dependency or load testing | — | High | Before any customer data (F-98) |
| R-8 | Approval fatigue: approvers approve without reading | Medium | Medium–high | Highlight changes, limit volume, user research (Chapter 28) |
| R-9 | Provider price changes (e.g. Gemini 3.6 Flash doubling on 2027-01-01 [E45]) | High | Medium | Per-agent model choice; bring-your-own-key |
| R-10 | Agent quality below user expectations | Unknown | High | Evaluation before launch (Chapter 28) |
| R-11 | Slack posts cannot be made idempotent | Low | Low | Warn before manual retry of a failed Slack approval |
| R-12 | Regulatory obligations in some sectors not assessed (e.g. EU AI Act high-risk uses [E105][E107]) | Depends on use | High | Compliance review per sector; avoid high-risk uses |

## What this book did not verify

For transparency: the book did not inspect CI runs on GitHub, build the Docker images, connect any OAuth provider, run Claude models, run the Supervisor live, measure performance, or test the system with real users. External facts were checked at their primary source where possible; items confirmed only through search summaries are flagged in the bibliography.
