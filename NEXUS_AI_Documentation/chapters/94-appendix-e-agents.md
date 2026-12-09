# Appendix E — Agent Catalog

This appendix lists the ten agent templates, their tools and live status, the model catalog, and the workflow, industry-pack and plan settings that configure agent work. Chapter 7 describes each agent and Chapter 12 the workflows.

## How agents are built

All ten agents are **configurations of one shared runtime**, not separate programs. A
configuration is a template in `apps/api/app/agents/templates.py`. Each template sets the
instructions, a tool allowlist, a model and an effort level. Every save creates a new immutable
row in `agent_versions`.

`apps/api/app/runtime/engine.py` runs every agent the same way:

1. Build the system prompt with `build_system_prompt` (`apps/api/app/ai/prompts.py`).
2. Call the model through `ProviderRouter` (`apps/api/app/ai/router.py`).
3. Check each requested tool with `evaluate_tool_call` (`apps/api/app/tools/policy.py`).
4. Run the tool, or record an approval request.
5. Repeat until the model answers or a limit is hit: steps, token budget or timeout.

The Supervisor is the only agent with extra behaviour. At depth 0 it is offered
`delegate_to_agent`, which starts a child run of another active agent (`_delegate` in
`engine.py`). A delegated agent can't delegate again.

## Agent catalog

"Live" means a real run in this environment on 2026-12-08, using Gemini `gemini-3.6-flash`.

Table: Agents — Agent catalog

| Agent            | Type               | Template effort | Tools (count)                                                                    | Can delegate  | Status                                                                                                                                                 |
| ---------------- | ------------------ | --------------- | -------------------------------------------------------------------------------- | ------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Supervisor       | `supervisor`       | high            | `workspace.get_organization`, `workspace.list_members` (2) + `delegate_to_agent` | Yes (depth 0) | Tested Delegation is covered by `test_supervisor_delegates_to_specialist` (scripted provider). Not run live: no Supervisor exists in the demo organization |
| Research Agent   | `research`         | high            | 2 Claude web tools + 7 read-only business tools (9)                              | No            | Verified Live (version 4): 6 steps, cited each finding. Income ($860.88) and the won deal ($1,234.50) matched the database. Web tools need a Claude model    |
| Sales Agent      | `sales`            | medium          | 2 Claude web tools + 7 CRM tools + `drafts.create` (10)                          | No            | Verified Live (version 3): CRM answer matched the database. In a workflow it drafted an email, which became a pending approval                               |
| Customer Success | `customer_success` | medium          | CRM, knowledge, drafts (7)                                                       | No            | Tested Template only; its tools are tested individually                                                                                                    |
| Marketing        | `marketing`        | medium          | 2 Claude web tools + knowledge + 4 marketing tools (7)                           | No            | Tested `test_marketing_agent_reads_and_drafts_with_approval`                                                                                               |
| Finance          | `finance`          | medium          | 4 read-only finance tools (4)                                                    | No            | Tested Finance tools tested; no live run                                                                                                                   |
| Operations       | `operations`       | medium          | members, 2 operations tools, knowledge (4)                                       | No            | Tested Operations tools tested; no live run                                                                                                                |
| Executive        | `executive`        | high            | organization, CRM, finance, operations and executive read tools (7)              | No            | Tested `test_executive_agent_reads_the_overview`                                                                                                           |
| Knowledge        | `knowledge`        | medium          | `knowledge.search` (1)                                                           | No            | Tested Search tested; no live run                                                                                                                          |
| Compliance       | `compliance`       | high            | **none** (0)                                                                     | No            | Partial Instructions only. It can review only the text it's given (for example in the real-estate pack); it has no tools to look anything up                |

Every template's default model is `claude-opus-5-5`. When only Gemini is connected, new
template agents start on `gemini-3.6-flash` and the Claude-only web tools are dropped
(`fit_template_config` in `apps/api/app/ai/router.py`). The live Research and Sales agents
were moved to Gemini by hand by creating new versions.

## Agent templates

Source: `apps/api/app/agents/templates.py`. Default model for every template: `claude-opus-5-5`; when only Gemini is connected, new agents start on `gemini-3.6-flash` without Claude-only tools (`fit_template_config`, `apps/api/app/ai/router.py`).

Table: Agents — Agent templates

| Template                                    | Effort | Tools                                                                                                                                                                                              | Count |
| ------------------------------------------- | ------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----- |
| Supervisor (`supervisor`)                   | high   | `workspace.get_organization`, `workspace.list_members`                                                                                                                                             | 2     |
| Research Agent (`research`)                 | high   | `web.search`, `web.fetch`, `knowledge.search`, `crm.search_contacts`, `crm.get_contact`, `crm.pipeline_summary`, `finance.summary`, `marketing.campaign_performance`, `executive.overview`         | 9     |
| Sales Agent (`sales`)                       | medium | `web.search`, `web.fetch`, `crm.search_contacts`, `crm.get_contact`, `crm.pipeline_summary`, `crm.referral_summary`, `crm.follow_ups`, `crm.log_interaction`, `crm.set_follow_up`, `drafts.create` | 10    |
| Customer Success Agent (`customer_success`) | medium | `crm.search_contacts`, `crm.get_contact`, `crm.follow_ups`, `crm.log_interaction`, `crm.set_follow_up`, `knowledge.search`, `drafts.create`                                                        | 7     |
| Marketing Agent (`marketing`)               | medium | `web.search`, `web.fetch`, `knowledge.search`, `marketing.list_campaigns`, `marketing.list_content`, `marketing.campaign_performance`, `marketing.draft_content`                                   | 7     |
| Finance Agent (`finance`)                   | medium | `finance.summary`, `finance.budget_status`, `finance.list_transactions`, `finance.receivables`                                                                                                     | 4     |
| Operations Agent (`operations`)             | medium | `workspace.list_members`, `operations.overview`, `operations.recent_failures`, `knowledge.search`                                                                                                  | 4     |
| Executive Agent (`executive`)               | high   | `workspace.get_organization`, `crm.pipeline_summary`, `crm.referral_summary`, `finance.summary`, `finance.receivables`, `operations.overview`, `executive.overview`                                | 7     |
| Knowledge Agent (`knowledge`)               | medium | `knowledge.search`                                                                                                                                                                                 | 1     |
| Compliance Agent (`compliance`)             | high   | — (none)                                                                                                                                                                                           | 0     |

## Model catalog

Source: `apps/api/app/ai/catalog.py`.

Table: Agents — Model catalog

| Model                   | Provider  | Efforts                       |
| ----------------------- | --------- | ----------------------------- |
| `claude-opus-5-5`       | anthropic | low, medium, high, xhigh, max |
| `claude-sonnet-5-5`     | anthropic | low, medium, high, xhigh, max |
| `claude-haiku-5-5`      | anthropic | low, medium, high, xhigh, max |
| `claude-fable-5-2`      | anthropic | low, medium, high, xhigh, max |
| `gemini-4-hydrogen`     | gemini    | low, medium, high, xhigh      |
| `gemini-3.6-flash`      | gemini    | low, medium, high             |
| `gemini-3.5-flash-lite` | gemini    | low, medium, high             |

## Workflows

Table: Agents — Workflows

| Aspect      | Implementation                                                                                                                                                                               | Evidence                                                            |
| ----------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------- |
| Steps       | 1–10 ordered steps, each an agent plus an instruction (`schemas/workflows.py`, `MAX_STEPS = 10`). Each step runs as an ordinary task, so tool policy and approvals apply                     | `integration/test_workflows.py`; live run on 2026-12-08             |
| Conditions  | `always`, `previous_contains`, `previous_not_contains`: case-insensitive substring checks on the previous step's output                                                                      | Live: see the discrepancy D-12 about substring matching             |
| Triggers    | Enum `workflow_trigger`: `manual`, `schedule` (15 min to 7 days), `event` (secret webhook URL), `inbox` (new Gmail/Outlook email, polled every 120 s), `slack` (new channel message, polled) | `runtime/workflows.py`, `runtime/inbound.py`, `routes/workflows.py` |
| Run history | `workflow_runs` with per-step state, the trigger payload and the result                                                                                                                      | `GET /workflow-runs*`                                               |
| Failure     | A failed step fails the run. Runs can be cancelled. Schedules don't overlap                                                                                                                  | `test_schedule_starts_due_runs_without_overlap`                     |
| Builder UI  | A form with ordered steps (`components/workflows/workflows-view.tsx`); no visual canvas                                                                                                      | web `workflows.test.tsx`                                            |

## Industry packs

Defined in `apps/api/app/agents/industry.py` and applied by `apps/api/app/services/industry.py`
(admins only; the plan is checked first; applying a pack again reuses existing agents and skips
existing workflows; pack workflows are installed with manual triggers, so nothing runs on its own).

Table: Agents — Industry packs

| Pack                  | Agents (with an industry focus added)   | Workflows                                    |
| --------------------- | --------------------------------------- | -------------------------------------------- |
| Professional services | Sales, Customer Success, Finance        | Qualify a new enquiry; Receivables review    |
| E-commerce            | Customer Success, Marketing, Operations | Triage a customer message; Campaign brief    |
| Software (SaaS)       | Sales, Customer Success, Executive      | Churn risk review; Weekly leadership summary |
| Real estate agency    | Sales, Marketing, Compliance            | Listing description; Buyer enquiry reply     |

## Plans

`apps/api/app/core/plans.py`, enforced by `services/plans.py`. Limits count real rows in the
organization.

Table: Agents — Plans

| Plan     | Members | Agents | Workflows | Documents | Tokens per month |
| -------- | ------- | ------ | --------- | --------- | ---------------- |
| Free     | 5       | 10     | 10        | 100       | 1,000,000        |
| Team     | 50      | 100    | 200       | 5,000     | 25,000,000       |
| Business | 500     | 1,000  | 2,000     | 50,000    | 250,000,000      |

Plans are changed by an operator with `python -m app.cli set-plan`. No payment provider is
integrated.
