# Command Center and Task Experience

The previous chapters described what happens on the server. This chapter describes what a person sees: the dashboard where work starts, the Command Center where it can be watched step by step, the Tasks page where results are kept, and the Activity page that summarises how the agents are performing. It also records honestly the one module page in this area that is still a placeholder.

## The dashboard

![The dashboard of the demo organization: a task composer, tiles for running and completed tasks and active agents, the pending-approvals list, platform status and the setup checklist. Captured from the local development build on 2026-12-08 (dark theme).](../assets/screenshots/13-1-dashboard.png "Dashboard")

The dashboard (`app/(app)/page.tsx`, components in `components/dashboard/`) is the landing page after sign-in. Each element shows live data; none uses sample values.

Table: Dashboard elements and their data sources

| Element | Component | Data | Refresh |
| --- | --- | --- | --- |
| Task composer | `task-composer.tsx` | Posts to `POST /tasks` with an optional agent | On submit |
| Running / completed tasks | `task-count-tiles.tsx` | `GET /tasks/stats` | While tasks are active |
| Active agents | `active-agents-tile.tsx` | `GET /agents` | On load |
| Pending approvals | `pending-approvals.tsx` | `GET /approvals?status=pending` | Every 15 s |
| Platform status | `platform-status.tsx` | Health endpoint: PostgreSQL, the pgvector extension and Redis, with latency and version (`services/health.py`) | Every 30 s |
| Setup checklist | `setup-checklist.tsx` | Five steps: platform infrastructure, organization, AI provider, first agent, business tools | Follows platform status |

The setup checklist deserves a note. Its source comment states the rule: *each completed step reflects live state, never an assumption*. Of its five steps, "Platform infrastructure" follows the health checks, "Connect an AI provider" follows the AI catalog (whether a provider key is configured), and "Configure your first agent" follows the agent list; "Sign in and create your organization" is necessarily complete inside the app. If the AI key is removed later, that step returns to *needs attention*. The fifth step, "Connect business tools", is always shown as *not started* in the current code — a small inconsistency with the rule, recorded in Chapter 40.

## The Command Center

![The Command Center showing a finished Research Agent task: the request, the agent and model, a live timeline of model turns and tool calls with their inputs and outputs, token counts, and the final answer. Captured on 2026-12-08 from the recorded run described in Chapter 10.](../assets/screenshots/13-2-command-center.png "Command Center")

The Command Center (`components/tasks/command-center.tsx`, `task-timeline.tsx`) is the window into a run. A person submits a request — optionally choosing an agent — and then sees, as it happens:

- the task's status badge (`queued`, `running`, `succeeded`, `failed`, `cancelled`);
- each **model turn**, with step number, model, stop reason and tokens;
- each **tool call**, with the tool's name, its level, the decision (*allowed*, *denied*, *approval required*), its input and its output;
- **delegations** as nested runs, when a Supervisor hands work to a specialist (Chapter 8);
- **approval requests**, with a link to the Approvals page;
- warnings (for example an answer truncated at `max_tokens`) and errors with their codes;
- the final answer, rendered as Markdown.

The timeline is assembled from `GET /tasks/{id}/timeline` (the task, its runs and their events) and polled every 1.5 seconds while the task is active (`POLL_MS = 1500` in `hooks/use-tasks.ts`); polling stops automatically when the task finishes. There is no WebSocket or server-sent-events channel.

> **Analysis.** Polling every 1.5 s is simple and robust behind proxies, and it stops when nothing is running, so idle cost is zero. At scale, many people watching many runs would generate many small requests; server-sent events would be the natural next step (Chapter 35). The more important property is that the timeline shows **recorded** events, not a reconstruction: what a person sees is exactly what the audit trail contains.

### Transparency as a design principle

Many agent products show a "thinking…" spinner and then an answer. The Command Center instead shows every tool the agent used and every value it received. This matters for trust in two ways. First, a person can check that an answer is grounded — for the recorded Research run, that the income figure came from `finance.summary` and not from the model's imagination. Second, a person can see what the agent *did not* do: a Level 2 action appears as *approval required*, not as performed.

## The Tasks page

![The Tasks page: a filterable list of tasks with status, agent, tokens and time, and the selected task's request, answer and actions (follow up, cancel, retry). Captured on 2026-12-08.](../assets/screenshots/13-3-tasks.png "Tasks page")

The Tasks page (`components/tasks/tasks-view.tsx`) is the history of all work in the organization. It lists tasks with filters by status and agent, paginated by `GET /tasks`. For a selected task it shows the request, the answer, the token totals and three actions:

Table: Task actions

| Action | Endpoint | Allowed when | Effect |
| --- | --- | --- | --- |
| Follow up | `POST /tasks` with `follow_up_of` | Task finished | New task in the same conversation; the last ten succeeded turns are replayed as history |
| Cancel | `POST /tasks/{id}/cancel` | `queued` or `running` | Sets `cancel_requested_at`; the run stops before its next model turn |
| Retry | `POST /tasks/{id}/retry` | Finished | Creates a **new** task with the same input; the old one is unchanged |

Conversations (`GET /tasks/conversations`) group follow-ups, so a back-and-forth with an agent reads as one thread.

> **Internal evidence.** The demo organization's task history on 2026-12-09 holds seven tasks: five succeeded (all on `gemini-3.6-flash`, together 37,017 input and 9,399 output tokens) and two failed — one `provider_bad_request` and one `provider_billing`, both from attempts to use Claude before Anthropic credits were available. The failures are shown with their codes and safe messages, which is how a person learns that the cause was the provider account, not the agent.

## The Activity page

![The Activity page: agent run statistics for the last 7, 30 or 90 days — runs, success rate, average duration, tokens — and a per-agent performance table with daily bars. Captured on 2026-12-08.](../assets/screenshots/10-3-activity.png "Activity page")

The Activity page (`components/insights/activity-view.tsx`) summarises agent runs over 7, 30 or 90 days from `GET /activity/stats?days=` (`services/insights.py`). It reports the number of runs, how many succeeded, failed, were cancelled or are running, the success rate, the average duration, input and output tokens, and the same figures **per agent**. A companion Usage view (`GET /usage`) breaks tokens and estimated cost down by model and by day; cost is estimated from the list prices in the model catalog (Chapter 9) and labelled as an estimate.

## The Research page: an honest placeholder

![The Research page as it appears today: the module is labelled "Planned · Phase 3", states what it will do and what it depends on, and advises running research as a task with the Research Agent in the meantime. It renders no sample data. Captured on 2026-12-08.](../assets/screenshots/28-research-placeholder.png "Research module placeholder")

The navigation lists a **Research** module whose availability in `config/navigation.ts` is `"planned"`. Its page uses the shared `ModulePage` component, which — by its own documented rule — "states plainly what the module will do and what it depends on, and never renders sample data". The page's description points people to the working alternative: run research as a task with the Research Agent, as in the recorded example of Chapter 10.

Table: Status of the Command Center area

| Capability | Status |
| --- | --- |
| Dashboard with live tiles, approvals, platform status, setup checklist | Implemented and verified (screenshots, component tests) |
| Command Center live timeline with tool inputs and outputs | Implemented and verified (live runs, screenshot) |
| Tasks list, follow-up conversations, cancel, retry | Implemented and verified (integration tests, live use) |
| Activity statistics and usage with estimated cost | Implemented and verified (live data, screenshot) |
| Saved research reports page | Planned (placeholder page; the Research Agent works through tasks) |
| Push updates (SSE/WebSocket) | Proposed future enhancement |

> **Analysis.** The interface follows a principle that runs through the whole product: never show what is not true. Placeholders say "Planned" rather than showing mock charts; checklist steps reflect live state; timelines show recorded events. For a product whose value depends on being trusted with business actions, this is a strength worth preserving as the product grows.
