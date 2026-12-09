# Agent Execution Lifecycle

This chapter follows one request from the moment a person presses *Send* to the moment the answer appears, naming the code that handles each step. It is the most detailed walk through the runtime in the book and the reference for anyone debugging a run.

## Overview

![End-to-end sequence: the person submits a task; the API checks role, rate limit and monthly token limit, inserts a queued task and audits it; a worker claims it with `FOR UPDATE SKIP LOCKED` and a lease; the executor loads the agent version, delegates and conversation history; the loop alternates model turns and policy-checked tool calls until an answer or a limit; outcomes and timeline are recorded. Source: `docs/architecture/flows.md` ("Running a task"), rendered unchanged.](../diagrams/svg/repo-flows-running-a-task.svg "Running a task")

![Task states: a task is created `queued` by `POST /tasks` or a workflow step; a worker moves it to `running`; it ends `succeeded`, `failed` (error, refusal, token limit, maximum steps or lost lease) or `cancelled` (a person cancels while queued or running). Source: `docs/architecture/flows.md`, rendered unchanged.](../diagrams/svg/repo-flows-task-lifecycle.svg "Task lifecycle")

The lifecycle has fourteen stages. The table maps each to its implementation; the sections that follow explain them.

Table: The fourteen stages of a task

| # | Stage | Where | Process |
| --- | --- | --- | --- |
| 1 | Request validation | `schemas/tasks.py` (`TaskCreate`; input 1–8,000 characters) | API |
| 2 | Authentication | `api/deps.py` (access token → live session) | API |
| 3 | Organization context | `api/deps.py` (membership, two-factor policy, `require_role(MEMBER)`) | API |
| 4 | Task creation | `routes/tasks.py` `create_task`; `services/tasks.py` `create_task` | API |
| 5 | Worker processing | `worker.py` (`claim`, leases) | Worker |
| 6 | Agent loading | `runtime/executor.py` (`_load_spec`, delegates) | Worker |
| 7 | Context construction | `ai/prompts.py`, `executor.py` (`_conversation_history`) | Worker |
| 8 | Model requests | `runtime/engine.py` `run_agent` → `ProviderRouter.generate` | Worker |
| 9 | Tool selection | The model's `tool_use` blocks | Model |
| 10 | Policy validation | `tools/policy.py` `evaluate_tool_call` | Worker |
| 11 | Approval handling | `engine.py` `_handle_tool_use`; `runtime/recorder.py` `create_approval` | Worker |
| 12 | Tool execution | Tool handler in a tenant session with a `ToolContext` | Worker |
| 13 | Event recording | `runtime/recorder.py` (`run_events`, `tool_calls`, `usage_records`) | Worker |
| 14 | Result delivery | Task row updated; Command Center polls `GET /tasks/{id}/timeline` | API + web |

## Stages 1–3: validation, authentication and organization context

The web app's task composer (dashboard) or the Command Center posts to `/api/v1/tasks`; the Next.js proxy forwards it with the person's cookies and the `X-Organization-ID` header. FastAPI validates the body (`TaskCreate`: `input` trimmed, 1–8,000 characters; optional `agent_id`; optional `follow_up_of`). The dependency chain in `api/deps.py` then resolves the access token to a live session, checks the person's membership in the organization (404 if none), enforces the organization's two-factor requirement (403 `two_factor_required`) and requires at least the **member** role — viewers cannot submit tasks.

## Stage 4: task creation

The route checks two things before writing anything: that **some** AI provider is configured (otherwise 503 `provider_not_configured`, never a silent queue), and that the organization is under its hourly task limit (`TASKS_PER_HOUR`, default 60; 429 otherwise). The service then:

1. Resolves the conversation: a new task starts a new conversation (its own id); a follow-up joins the earlier task's `conversation_id` and, if no agent is given, reuses the earlier agent.
2. Resolves the agent: the requested agent, or by default the organization's active **Supervisor**.
3. Checks the plan: `plans.require_tokens` refuses new work if the monthly token limit has been reached.
4. Inserts the task with status `queued` and zero tokens, writes a `task.created` audit entry, and commits both in one transaction.

The API answers **202 Accepted** with the task. The worker sees the task only after the commit, so a task never runs half-created. Workflow steps reuse the same service with `commit=False`, so a step task and its workflow-run update commit atomically.

## Stage 5: worker processing

Each worker process runs `WORKER_CONCURRENCY` slots (default 2). An idle slot claims work with one statement:

```sql
UPDATE tasks SET status = 'running', lease_expires_at = now() + interval '120 seconds', …
WHERE id = (
  SELECT id FROM tasks
  WHERE status = 'queued' AND cancel_requested_at IS NULL
  ORDER BY created_at
  FOR UPDATE SKIP LOCKED
  LIMIT 1
)
RETURNING id;
```

`SKIP LOCKED` lets any number of workers claim concurrently without blocking each other or double-claiming. The lease (`TASK_LEASE_SECONDS`, default 120) is renewed every lease/3 while the task runs. If a worker dies, `reap_expired_leases` fails the task as `worker_lost` once the lease expires. The claim runs in a **system session** (it must see every organization's queue); everything after it runs in tenant sessions.

## Stage 6: agent loading

`execute_task` (`runtime/executor.py`) reads the task in a system session — the only cross-tenant read in the executor — and from then on opens **tenant sessions as the task's creator**. It loads the organization's name and policy (`auto_execute_level_1`, `approval_ttl_hours`), the agent and its **current version** as an immutable `AgentSpec` (instructions, model, effort, temperature, tools, limits). A missing or disabled agent fails the task with `agent_unavailable`. For a Supervisor, every other active non-Supervisor agent is loaded as a delegate (Chapter 8).

## Stage 7: context construction

The engine assembles the request in a fixed order: platform preamble → role → organization instructions (`build_system_prompt`), then up to ten earlier succeeded turns of the conversation as user/assistant pairs (`_conversation_history`, newest ten, replayed oldest first), then the task input. The tool list is the agent version's allowlist, mapped to provider tool definitions, plus `delegate_to_agent` for a Supervisor at depth 0.

## Stages 8–9: model requests and tool selection

Each step of the loop in `run_agent`:

1. checks whether cancellation was requested (`cancel_requested_at`); if so the run stops with `cancelled`;
2. sends a `GenerationRequest` through the provider router;
3. adds the turn's usage to the run total and records a `model.turn` event (step number, stop reason, model, fallback flag, input and output tokens), plus `tool.server` events for any Anthropic server tool use and a `model.fallback` event if the fallback model answered;
4. fails the run with `token_budget_exceeded` if the run total exceeds the version's `token_budget`;
5. acts on the stop reason: `pause_turn` → resend; `tool_use` → handle each tool call **in order** and append the results; `refusal` → fail with `refused`; `max_tokens` → record a `run.warning` and return the truncated answer; anything else → return the answer.

The whole run is wrapped in a timeout (`timeout_seconds`, default 180 → `agent_timeout`), and the loop ends with `max_steps_exceeded` if the step limit (default 10) is reached without an answer.

## Stage 10: policy validation

![The policy decision for each tool call: unknown tools and tools off the agent version's allowlist are denied; Level 0 runs now; Level 1 runs now only if the organization enabled auto-run, otherwise becomes an approval; Level 2 always becomes an approval, and the model is told it is pending. Source: `docs/architecture/flows.md`, rendered unchanged.](../diagrams/svg/repo-flows-tool-policy-decision.svg "Tool policy decision")

`_handle_tool_use` looks the tool up by the provider-facing name, then calls `evaluate_tool_call` with the tool name, the agent version's allowlist, the registry and the organization policy. The decision is one of *allow*, *deny* or *require approval*, with the tool's level and a reason. A denied call is recorded (`tool_calls.status = denied`, `tool.denied` event) and the model receives "Not permitted: *reason*" as an error result. Then the input is validated against the tool's Pydantic model; invalid input is recorded as a failed call and returned to the model as "Invalid input: …" so it can correct itself.

## Stage 11: approval handling

For *require approval*, the engine serialises the validated arguments to JSON (the **payload**), creates an approval through the recorder — tool name, level, a human-readable summary, the task title as context, the payload, its SHA-256 hash and an expiry of `approval_ttl_hours` (default 24) — records the tool call as `approval_required` and an `approval.required` event, and returns this text to the model:

> "Submitted for human approval (request *id*). It has NOT been performed and will run only if a person approves it. Tell the user it is awaiting approval."

The run then **continues**. It does not pause, wait or resume later. When a person approves, the gateway executes the stored payload independently of the run, as the approver (Chapter 11). This design keeps runs short and their token cost bounded, and it means an approval can be decided hours later without holding a worker slot.

## Stage 12: tool execution

For *allow*, the handler runs inside its own tenant session (as the task's creator) with a `ToolContext` carrying the organization, user, task id and agent name, under a 30-second timeout. Its output is serialised, capped at 20,000 characters and returned to the model; the call is recorded as `completed` with its input and output, and a `tool.call` event is written. A handler exception is caught, recorded as `failed` with a safe message, emitted as a `tool.failed` event and returned to the model as an error, so a single failing tool does not end the run.

## Stage 13: event recording

The recorder (`runtime/recorder.py`) writes four kinds of rows, each in its own short tenant transaction so the timeline is visible while the run is still going:

Table: What a run records

| Table | One row per | Key fields |
| --- | --- | --- |
| `agent_runs` | Agent execution (parent and children) | agent, version, model, depth, `parent_run_id`, steps, tokens, status, error |
| `tool_calls` | Tool request | tool name, level, decision, status, input, output, error, timing |
| `run_events` | Timeline entry | type (`model.turn`, `tool.call`, `tool.denied`, `tool.failed`, `tool.server`, `approval.required`, `delegation.*`, `run.warning`, `model.fallback`, …), message, data |
| `usage_records` | Model usage | model, input/output tokens, estimated cost |

`run_events` are insert-only. Event messages are written for people ("Sales Agent used Search contacts", "Approval requested: Draft email to …") so the Command Center can show them without interpretation.

## Stage 14: result delivery

When the run ends, the executor sets the task's status (`succeeded`, `failed` with `error_code` and a safe `error_message`, or `cancelled`), its result text, its token totals (summed over all its runs) and its finish time. The Command Center (`components/tasks/command-center.tsx`) polls `GET /tasks/{id}/timeline` and `GET /runs/{id}/events` and renders the timeline live; the Tasks page shows the result and lets a member ask a follow-up (`follow_up_of`), cancel a queued or running task, or retry a finished one, which creates a **new** task with the same input.

## A recorded example

> **Internal evidence.** On 2026-12-08 a member asked the Research Agent (version 4, `gemini-3.6-flash`): "Research our business: what does our CRM pipeline, …". The worker claimed the task, the agent took six model turns and made seven Level 0 tool calls — `executive.overview`, `crm.pipeline_summary`, `finance.summary`, `knowledge.search` (twice), `crm.search_contacts`, `crm.get_contact` — and returned a cited report. The task recorded 18,111 input and 4,716 output tokens. The figures in the answer (income $860.88; a won deal of $1,234.50) matched the database. All 59 run events and 14 tool calls in the demo organization can be inspected in the Command Center ([[fig:13-2-command-center]]).

## Failure handling summary

Table: Failure codes a task can end with

| Code | Cause | Retried automatically? |
| --- | --- | --- |
| `provider_not_configured` | No AI key (at submission: 503) | — |
| `agent_unavailable` | Agent missing or disabled | No |
| `plan_limit_reached` | Monthly token limit reached | No |
| `max_steps_exceeded` | Step limit without an answer | No |
| `token_budget_exceeded` | Run total above the version's budget | No |
| `agent_timeout` | Run exceeded `timeout_seconds` | No |
| `refused` | Model refusal | No |
| `provider_*` | Provider error (billing, auth, bad request, overload, timeout, unreachable) | Gemini 5xx retried twice inside the call; the task is not |
| `worker_lost` | Lease expired (worker crashed) | No — a person may retry |

> **Analysis.** The decision never to retry tasks automatically is correct for an agent platform: a run may have created approvals or drafts before failing, and replaying it could duplicate them. Retrying is left to a person, who sees the timeline first. The trade-off is that transient failures (a provider outage) need manual retries; a future enhancement could retry automatically only when the failed run recorded no tool calls above Level 0 (Chapter 35).
