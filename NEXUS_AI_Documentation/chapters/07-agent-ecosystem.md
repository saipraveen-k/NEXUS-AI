# The Complete NEXUS AI Agent Ecosystem

This chapter documents every agent that exists in the code. All ten are **templates** defined in `apps/api/app/agents/templates.py` and run by one shared runtime (`apps/api/app/runtime/engine.py`). No agent in this chapter is hypothetical; where an agent's capability is weaker than its name suggests, the limitation is stated. Proposed agents are listed separately at the end and labelled as proposals.

## How agents are built and managed

An organization does not get agents automatically. An admin adds an agent from a template (`POST /agents/from-template`) or creates a custom one (`agent_type = custom`). Adding a template copies its configuration into an ordinary agent with **version 1**. From then on:

- Every edit creates a new immutable row in `agent_versions`; the agent's `current_version` moves forward. Old versions cannot be changed — row-level security and the service refuse it (`test_versions_are_append_only`, `test_rls_makes_versions_immutable_and_scoped`).
- Every task records the agent version it ran, so any answer can be traced to the exact instructions, model and tool allowlist that produced it.
- An admin can disable and re-enable an agent; both actions are audited. A task for a disabled agent fails with `agent_unavailable`.
- Agent configuration (`AgentConfig` in `apps/api/app/schemas/agents.py`) is validated on save: the model must exist in the catalog, the effort level must be one the model supports, every tool must exist, and Claude-only server tools (`web.search`, `web.fetch`) are refused for Gemini models.

Table: Who can do what with agents (from `require_role` in the routes)

| Action | Minimum role | Route |
| --- | --- | --- |
| List and view agents and versions | Viewer | `GET /agents`, `GET /agents/{id}`, `GET /agents/{id}/versions` |
| Create, edit, disable, enable | Admin | `POST /agents`, `POST /agents/from-template`, `PATCH /agents/{id}`, versions |
| Test run in the Agent Studio | Admin | `POST /agents/{id}/test` (one model call, no tools, 30 per hour per organization) |
| Submit a task to an agent | Member | `POST /tasks` (60 per hour per organization) |
| Approve or reject the agent's proposed actions | Admin | `POST /approvals/{id}/approve`, `/reject` |

![The Agents page of the live application (2026-12-09, organization "Workflow Demo Co"): the agents added to this organization, each with its type, model, version and status. Source: screenshot of `http://localhost:3000/agents` captured by `tools/capture.mjs`.](../assets/screenshots/7-7-agents.png "Agents page")

![The Agent Studio for the Research Agent (version 4, `gemini-3.6-flash`): instructions, model and effort, tool allowlist, limits, version history and a test panel. Source: screenshot of `/agents/{id}` captured from the running application.](../assets/screenshots/7-6-agent-studio.png "Agent Studio")

## The ecosystem

![The Supervisor holds two workspace tools plus the synthetic `delegate_to_agent` tool and can hand a sub-task to any of the nine specialist templates (one level deep). Research and Sales are highlighted because they are the two agents run live in this environment. Source: `apps/api/app/agents/templates.py`, `apps/api/app/runtime/engine.py`.](../diagrams/svg/new-agent-ecosystem.svg "Agent ecosystem")

## Model defaults

Every template's default model is `claude-opus-5-5`. When an organization's deployment has only a Gemini key configured, `fit_template_config` in `apps/api/app/ai/router.py` starts new template agents on `gemini-3.6-flash` and drops the Claude-only web tools. In the live demo organization, the Research and Sales agents were moved to Gemini by hand by creating new versions, because the Anthropic account had no API credits.

## Agent responsibility matrix

Table: Agent responsibility and tool matrix (✓ = on the template's allowlist)

| Tool (level) | Sup | Res | Sal | CS | Mkt | Fin | Ops | Exe | Kno | Com |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `workspace.get_organization` (0) | ✓ | | | | | | | ✓ | | |
| `workspace.list_members` (0) | ✓ | | | | | | ✓ | | | |
| `web.search`, `web.fetch` (0, Claude only) | | ✓ | ✓ | | ✓ | | | | | |
| `knowledge.search` (0) | | ✓ | | ✓ | ✓ | | ✓ | | ✓ | |
| `crm.search_contacts`, `crm.get_contact` (0) | | ✓ | ✓ | ✓ | | | | | | |
| `crm.pipeline_summary` (0) | | ✓ | ✓ | | | | | ✓ | | |
| `crm.referral_summary` (0) | | | ✓ | | | | | ✓ | | |
| `crm.follow_ups` (0) | | | ✓ | ✓ | | | | | | |
| `crm.log_interaction`, `crm.set_follow_up` (1) | | | ✓ | ✓ | | | | | | |
| `drafts.create` (1) | | | ✓ | ✓ | | | | | | |
| `finance.summary` (0) | | ✓ | | | | ✓ | | ✓ | | |
| `finance.budget_status`, `finance.list_transactions` (0) | | | | | | ✓ | | | | |
| `finance.receivables` (0) | | | | | | ✓ | | ✓ | | |
| `marketing.list_campaigns`, `marketing.list_content` (0) | | | | | ✓ | | | | | |
| `marketing.campaign_performance` (0) | | ✓ | | | ✓ | | | | | |
| `marketing.draft_content` (1) | | | | | ✓ | | | | | |
| `operations.overview` (0) | | | | | | | ✓ | ✓ | | |
| `operations.recent_failures` (0) | | | | | | | ✓ | | | |
| `executive.overview` (0) | | ✓ | | | | | | ✓ | | |
| `delegate_to_agent` (runtime) | ✓ | | | | | | | | | |
| **Tool count** | 2+1 | 9 | 10 | 7 | 7 | 4 | 4 | 7 | 1 | 0 |

The ten integration tools for Gmail, Google Calendar, Outlook and Slack (five Level 0, five Level 2) and `webhook.send` (Level 2) are on **no** template's allowlist. An admin must add them to an agent explicitly, after connecting the integration. This is a deliberate default: no agent can even *propose* an external send until a person has chosen to give it that tool.

## Agent permission model

![Tools by action level: 28 read tools run immediately if allowlisted; 4 internal tools run immediately only if the organization enabled Level 1 auto-run, otherwise they become approval requests; 6 external tools always become approval requests, which execute once after an admin approves the exact payload hash. Source: `apps/api/app/tools/builtin.py`, `apps/api/app/tools/policy.py`.](../diagrams/svg/new-permission-model.svg "Agent permission model")

An agent's effective permissions are the intersection of four things: its version's tool allowlist; each tool's action level; the organization's action policy (`auto_execute_level_1`, approval expiry); and the permissions of the **person who created the task**, because the executor runs the agent in a tenant session as that person, so row-level security limits what the agent can read to what that person can read.

## Agent lifecycle

![Agent states: created from a template or blank with version 1; each edit creates a new immutable version; an admin can disable and re-enable; a worker moves an active agent into a run and back. Tasks for a disabled agent fail with `agent_unavailable`. Source: `apps/api/app/agents/service.py`, `apps/api/app/runtime/executor.py`.](../diagrams/svg/new-agent-lifecycle.svg "Agent lifecycle")

## Agent communication

Specialists never talk to each other directly. There are exactly two communication paths: the Supervisor's `delegate_to_agent` tool (one level deep; Chapter 8, [[fig:new-supervisor-delegation]]) and workflow steps, where each step's output becomes the next step's fenced input (Chapter 12). Both paths are recorded: delegation as `delegation.started`, `delegation.finished` or `delegation.failed` run events and a child `agent_runs` row with `parent_run_id`; workflow steps as tasks linked to a `workflow_runs` row.

## Agent profiles

Each profile below follows the same fifteen points: purpose, responsibilities, configuration, instructions, input, context, tools, permission levels, output, delegation, database interactions, an example scenario, source references, status and limitations. Instructions are quoted in summary; the exact text is in `templates.py`. Every template's instructions end with the same closing rule: say exactly what is missing when data is lacking, and label any recommendation as a suggestion.

### Supervisor

Table: Supervisor profile

| Point | Detail |
| --- | --- |
| Purpose | "Understands requests, plans the work and delegates to specialist agents." |
| Responsibilities | Understand requests; classify tasks; create execution plans; select and delegate to agents; track results and synthesise the final response |
| Configuration | Type `supervisor`; effort `high`; default model `claude-opus-5-5` |
| Instructions | Restate the goal in one sentence, classify it into one of nine areas, produce a short numbered plan naming the specialist for each step; ask a clarifying question when the goal is ambiguous |
| Input | A task from a person, workflow step or trigger |
| Context | Platform preamble, role, instructions, conversation history; the delegate tool lists every active non-Supervisor agent with its description |
| Tools | `workspace.get_organization`, `workspace.list_members` (Level 0) + `delegate_to_agent` |
| Permission levels | Level 0 only; it cannot itself propose Level 1 or 2 actions — its specialists can |
| Output | A synthesised answer, typically including the specialists' findings and any approvals they requested |
| Delegation | Only agent allowed to delegate, and only at depth 0; children run at depth 1 and cannot delegate |
| Database interactions | Reads `organizations`, `memberships`; creates child `agent_runs` rows |
| Example | "Prepare a follow-up for Grace Hopper": delegate account research to the Research Agent, then a draft to the Sales Agent (see the case studies) |
| Source | `templates.py` (Supervisor), `engine.py` (`_delegate_tool`, `_delegate`), `executor.py` (delegate loading) |
| Status | **Implemented and verified** by `test_supervisor_delegates_to_specialist` (scripted provider). Not run live: the demo organization has no Supervisor |
| Limitations | No separate planner; the plan is model text. Delegation is sequential and one level deep. The template carries a stale note, "Delegation to other agents arrives with the agent runtime" — delegation already exists (finding T-06, Chapter 40) |

### Research Agent

Table: Research Agent profile

| Point | Detail |
| --- | --- |
| Purpose | "Researches approved sources and produces cited, structured reports." |
| Responsibilities | Research approved sources; compare findings; summarise evidence; produce structured reports with source references |
| Configuration | Type `research`; effort `high`; live version 4 on `gemini-3.6-flash` |
| Instructions | Report structure: Question, Key findings (each with a URL, document or record as its source), Points of disagreement, Confidence with a reason, Open questions. Start with the organization's own data; prefer primary sources; never state a fact without a source |
| Input | A research question |
| Context | Standard context; no delegation |
| Tools | `web.search`, `web.fetch` (Claude only), `knowledge.search`, `crm.search_contacts`, `crm.get_contact`, `crm.pipeline_summary`, `finance.summary`, `marketing.campaign_performance`, `executive.overview` |
| Permission levels | All Level 0: it can read widely and change nothing |
| Output | A cited report |
| Delegation | Receives delegated tasks from a Supervisor |
| Database interactions | Reads CRM, finance, marketing, knowledge and the executive overview |
| Example | Live, 2026-12-08: "Research our business: what does our CRM pipeline, …" — six model turns and seven Level 0 tool calls (`executive.overview`, `crm.pipeline_summary`, `finance.summary`, `knowledge.search` twice, `crm.search_contacts`, `crm.get_contact`), 18,111 input and 4,716 output tokens; income ($860.88) and the won deal ($1,234.50) matched the database |
| Source | `templates.py` (Research Agent) |
| Status | **Implemented and verified** (live on Gemini) |
| Limitations | On Gemini it has no web access, because the web tools are Anthropic server tools; Gemini grounding is not integrated |

### Sales Agent

Table: Sales Agent profile

| Point | Detail |
| --- | --- |
| Purpose | "Qualifies leads, researches prospects and recommends follow-ups." |
| Responsibilities | Lead qualification; prospect research from approved sources; recommend follow-ups; prepare sales summaries |
| Configuration | Type `sales`; effort `medium`; live version 3 on `gemini-3.6-flash` |
| Instructions | Support sales and referral work "including BNI chapter activity"; qualify against the user's criteria; propose follow-ups **as drafts for a human to send**; never fabricate referral, customer or deal information |
| Tools | Web tools (Claude only); `crm.search_contacts`, `crm.get_contact`, `crm.pipeline_summary`, `crm.referral_summary`, `crm.follow_ups` (Level 0); `crm.log_interaction`, `crm.set_follow_up`, `drafts.create` (Level 1) |
| Permission levels | Reads freely; every write becomes an approval request unless Level 1 auto-run is on |
| Output | Qualification summaries, follow-up recommendations, draft emails (as approvals or drafts) |
| Delegation | Receives delegated tasks |
| Database interactions | Reads `contacts`, `deals`, `referrals`, `interactions`; proposes rows in `interactions`, `contacts.next_follow_up_on`, `drafts` |
| Example | Live, 2026-12-08: in the "Hot lead follow-up" workflow, step 2 ("Draft outreach") took six model turns, called `crm.search_contacts` three times and `crm.get_contact` once, then `drafts.create`, which the policy turned into a pending approval |
| Source | `templates.py` (Sales Agent) |
| Status | **Implemented and verified** (live on Gemini) |
| Limitations | Cannot send email itself; Gmail/Outlook send tools must be added by an admin and are Level 2 |

### Customer Success Agent

Table: Customer Success Agent profile

| Point | Detail |
| --- | --- |
| Purpose | "Analyzes interactions, drafts support replies and flags retention risks." |
| Instructions | Summarise interactions; draft empathetic, accurate replies — never promising refunds, discounts or deadlines; flag churn signals with evidence |
| Tools | `crm.search_contacts`, `crm.get_contact`, `crm.follow_ups`, `knowledge.search` (Level 0); `crm.log_interaction`, `crm.set_follow_up`, `drafts.create` (Level 1) |
| Output | Interaction summaries, reply drafts, retention flags |
| Database interactions | As the Sales Agent, plus knowledge search |
| Example | An e-commerce pack workflow "Triage a customer message" (Chapter 30) |
| Status | **Implemented and verified** (template and each tool tested; no live run) |
| Limitations | No inbox access unless an admin adds Gmail/Outlook read tools; no ticketing integration |

### Marketing Agent

Table: Marketing Agent profile

| Point | Detail |
| --- | --- |
| Purpose | "Researches topics, plans campaigns and drafts content for review." |
| Instructions | Draft in the organization's voice; every draft is for human review; publishing always requires explicit approval; never invent statistics or testimonials |
| Tools | Web tools (Claude only); `knowledge.search`, `marketing.list_campaigns`, `marketing.list_content`, `marketing.campaign_performance` (Level 0); `marketing.draft_content` (Level 1) |
| Output | Campaign ideas, content drafts in `marketing_content` (status `draft`), performance analysis |
| Database interactions | Reads campaigns, content and recorded results; proposes content rows |
| Status | **Implemented and verified** by `test_marketing_agent_reads_and_drafts_with_approval` |
| Limitations | No publishing integration: "published" is recorded by a person (Chapter 18) |

### Finance Agent

Table: Finance Agent profile

| Point | Detail |
| --- | --- |
| Purpose | "Explains deterministic financial summaries, variances and anomalies." |
| Instructions | Use only numbers from data or system calculations; never estimate, round away or invent figures; show calculations; no investment advice; does not replace accounting controls |
| Tools | `finance.summary`, `finance.budget_status`, `finance.list_transactions`, `finance.receivables` (all Level 0) |
| Output | Explanations of the deterministic figures |
| Status | **Implemented and verified** (tools tested; no live run) |
| Limitations | Read-only by design: it cannot record or correct a transaction |

### Operations Agent

Table: Operations Agent profile

| Point | Detail |
| --- | --- |
| Purpose | "Analyzes workflows, finds bottlenecks and proposes improvements." |
| Instructions | Map the process, identify bottlenecks with evidence, rank improvements by impact and effort; keep measured facts separate from suggestions |
| Tools | `workspace.list_members`, `operations.overview`, `operations.recent_failures`, `knowledge.search` (all Level 0) |
| Status | **Implemented and verified** (tools tested; no live run) |
| Limitations | Sees only the platform's own operations (tasks, workflows, approvals), not the business's external processes |

### Executive Agent

Table: Executive Agent profile

| Point | Detail |
| --- | --- |
| Purpose | "Synthesizes business intelligence into management reports and options." |
| Instructions | Lead with the conclusion; present options as option / upside / risk / what would need to be true; keep facts and recommendations separate |
| Tools | `workspace.get_organization`, `crm.pipeline_summary`, `crm.referral_summary`, `finance.summary`, `finance.receivables`, `operations.overview`, `executive.overview` (all Level 0) |
| Output | Management reports; executive briefings stored in `executive_reports` with their fact sheet and hash (Chapter 20) |
| Status | **Implemented and verified** by `test_executive_agent_reads_the_overview` |
| Limitations | Briefing numbers are checked against the fact sheet, but the narrative's reasoning is not |

### Knowledge Agent

Table: Knowledge Agent profile

| Point | Detail |
| --- | --- |
| Purpose | "Answers questions from the organization's documents, with citations." |
| Instructions | Cite the document for every statement; if the documents don't contain the answer, say so rather than answering from general knowledge |
| Tools | `knowledge.search` (Level 0) |
| Status | **Implemented and verified** (search tested; no live run) |
| Limitations | Keyword (full-text) retrieval only; questions phrased with different words from the document may miss (Chapter 16) |

### Compliance Agent

Table: Compliance Agent profile

| Point | Detail |
| --- | --- |
| Purpose | "Reviews proposed actions against permissions and policies." |
| Instructions | For each proposed action: internal or external, data touched, risks, approve / change / reject with reasons; when in doubt recommend rejection; "Authorization itself is always decided by the platform, not by you" |
| Tools | **None** |
| Status | **Partially implemented** |
| Limitations | It can review only the text it is given — for example as a step in the real-estate pack's workflows. It has no tools to look up approvals, policies or records, and it is not wired into the approval gateway. Its responsibility "Block unauthorized actions" is performed by the policy engine, not by this agent |

## Industry variants

Industry packs (`apps/api/app/agents/industry.py`) reuse these templates and append an industry focus to their instructions. The professional-services pack adds Sales, Customer Success and Finance agents; e-commerce adds Customer Success, Marketing and Operations; SaaS adds Sales, Customer Success and Executive; real estate adds Sales, Marketing and Compliance. Applying a pack twice reuses existing agents (Chapter 21).

## Proposed agents (not implemented)

> **Analysis — proposed future enhancements.** The following agents do not exist in the code. They are suggestions that follow from the gaps above: a **Referral Matching Agent** that proposes introductions between referral partners from CRM data (Chapter 29); an **Evaluation Agent** that scores other agents' answers against fact sheets (Chapter 28); a **Compliance Reviewer with tools** that reads pending approvals and the organization's policy documents and attaches a recommendation to each approval card. Each would need new Level 0 tools; none would need new action levels.
