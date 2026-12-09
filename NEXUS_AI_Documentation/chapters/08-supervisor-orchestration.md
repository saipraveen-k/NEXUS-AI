# Supervisor and Multi-Agent Orchestration

The product brief describes orchestration as a pipeline: *user request → Supervisor → task analysis → agent selection → delegation → tool execution → result collection → final response*. This chapter traces that pipeline through the code and shows which steps are performed by deterministic code and which are left to the model. The distinction matters: the code steps are guaranteed; the model steps are probable.

## The orchestration pipeline, step by step

Table: The conceptual pipeline mapped to the implementation

| Conceptual step | Performed by | Where | Guaranteed? |
| --- | --- | --- | --- |
| User request | Person, workflow step or trigger creates a task | `POST /tasks`; `runtime/workflows.py` | Yes |
| Supervisor run | Worker claims the task and runs the Supervisor agent version | `worker.py`, `runtime/executor.py` | Yes |
| Task analysis | The model, following the Supervisor's instructions (restate goal, classify, numbered plan) | `agents/templates.py` (instructions) | No — model behaviour |
| Agent selection | The model chooses a value from the `agent` enum of `delegate_to_agent` | `engine.py` `_delegate_tool` | The *choice* is the model's; the *set of choices* is fixed by code |
| Delegation | Code validates and starts a child run | `engine.py` `_delegate` | Yes |
| Tool execution | The specialist's own loop, each call through the policy engine | `engine.py` `_handle_tool_use`, `tools/policy.py` | Yes |
| Result collection | The child's final text returns as the delegate tool's result | `engine.py` `_delegate` | Yes |
| Final response | The model synthesises; the run's text becomes the task result | `engine.py` `run_agent` | Content is the model's; recording is guaranteed |

## Agent selection: who can be delegated to

When the executor loads a task whose agent is of type `supervisor`, it loads every **other active agent of a non-Supervisor type** in the organization as a delegate (`runtime/executor.py`). The Supervisor's tool list is then extended with one synthetic tool:

```json
{
  "name": "delegate_to_agent",
  "description": "Hand a well-scoped subtask to a specialist agent in this organization. The agent works independently with its own tools and returns its answer to you. Give it all the context it needs; it cannot see this conversation.\nAvailable agents:\n- Research Agent: Researches approved sources and produces cited, structured reports.\n- Sales Agent: Qualifies leads, researches prospects and recommends follow-ups.\n…",
  "input_schema": {
    "type": "object",
    "properties": {
      "agent": {"type": "string", "enum": ["Research Agent", "Sales Agent", "…"]},
      "task": {"type": "string", "description": "Complete instructions for the agent."}
    },
    "required": ["agent", "task"],
    "additionalProperties": false
  },
  "strict": true
}
```

Three properties of this definition do the work of an orchestration framework:

1. **The enum is the roster.** The model cannot name an agent that does not exist or is disabled; strict tool schemas make the provider enforce the enum.
2. **The roster carries descriptions.** Each agent's one-line description (from its template or the admin's edit) is the only information the Supervisor has for routing, so writing good descriptions is part of configuring an organization.
3. **Context must be passed explicitly.** The description tells the model that the specialist "cannot see this conversation". The specialist receives only the `task` string as its input — not the Supervisor's history, not the user's original wording, not other specialists' results unless the Supervisor includes them.

## Delegation mechanics

![Sequence of a delegated request: the worker loads all active non-Supervisor agents as delegates; the Supervisor's model turn requests `delegate_to_agent`; code checks that the caller is a Supervisor at depth 0, that the agent is known and the task non-empty; a child run starts at depth 1 with `parent_run_id`; the specialist runs its own model turns and allowlisted tools; its answer (or an error) returns to the Supervisor as a tool result; the Supervisor continues to a final answer. Source: `apps/api/app/runtime/engine.py` (`_delegate`), `apps/api/app/runtime/executor.py`.](../diagrams/svg/new-supervisor-delegation.svg "Supervisor delegation sequence")

When the model requests `delegate_to_agent`, `_delegate` in `engine.py` performs four checks before anything runs. The calling agent must be of type `supervisor`; the current depth must be 0; the named agent must be in the delegate set; and the task text must be non-empty. If any check fails, the call is recorded as a denied tool call and the model receives "Delegation is not available here." or "Unknown agent." as an error result.

If the checks pass, the engine records a `delegation.started` event (with the first 2,000 characters of the sub-task) and calls `run_agent` recursively for the specialist with `depth = 1` and `parent_run_id` set to the Supervisor's run. The child run:

- uses **its own** agent version: its instructions, model, effort, tool allowlist and limits;
- runs in the same execution context — the same organization, the same acting person (the task's creator), the same organization policy and the same approval expiry;
- does **not** receive the delegate tool, so it cannot delegate further;
- records its own model turns, tool calls and events under its own run id, so the Command Center shows a nested timeline.

## Execution depth

Depth is limited to one level by two independent rules: the delegate tool is only added at depth 0, and `_delegate` refuses at any depth other than 0. A specialist therefore cannot start a chain, and a Supervisor cannot delegate to another Supervisor (Supervisors are excluded from the delegate set).

> **Analysis.** One level is a conservative and well-justified limit. Multi-agent research systems such as AutoGen [E57] and MetaGPT [E58] support richer topologies, but each extra level multiplies cost and makes failures harder to attribute. In a business setting where every run's tokens are paid for and every action must be explainable to an approver, a flat hierarchy is easier to govern. The limit can be raised later if evaluation (Chapter 28) shows a need.

## Task decomposition

There is no planner component, task graph or scheduler for sub-tasks. Decomposition is the model's job, guided by the Supervisor's instructions to restate the goal, classify it, and produce a short numbered plan naming the specialist for each step. Delegations happen **sequentially**: the engine handles the tool calls of one model turn one after another, and the Supervisor sees each specialist's result before deciding the next step. If a model requests several delegations in a single turn, they still run one after the other.

> **Analysis.** Sequential delegation is slower than parallel fan-out but has two advantages: later steps can use earlier results, and the cost of a request grows linearly and predictably. Parallel delegation is a reasonable future enhancement for independent sub-tasks (Chapter 28).

## Context transfer and result aggregation

Context flows *down* only through the `task` string and *up* only through the specialist's final text, which becomes the delegate tool's result in the Supervisor's conversation. The specialist's intermediate tool results are not passed up; only its answer is. Aggregation — combining two specialists' answers into one response — is done by the Supervisor's model in its final turn. The task's stored result is the Supervisor's final text, and the task's token totals are summed over all of its runs, parent and children (`runtime/executor.py`).

## Error handling

Table: Failure modes during orchestration and their handling

| Failure | Handling | Event |
| --- | --- | --- |
| Delegation refused (not a Supervisor, wrong depth, unknown agent, empty task) | Denied tool call; error result to the Supervisor | tool call `denied` |
| Specialist fails (limit, refusal, tool failure that ends the run, provider error) | `RunFailedError` caught; error result "*Agent* failed: *reason*" to the Supervisor, which can recover or report | `delegation.failed` |
| Specialist requests a Level 1/2 action | Approval created under the child run; the specialist is told it is pending and normally reports that | `approval.required` |
| Supervisor exceeds its own limits | Whole task fails (`max_steps_exceeded`, `token_budget_exceeded`, `agent_timeout`) | task `failed` |
| Task cancelled | Checked before every model turn of every run; the whole task stops | task `cancelled` |

## Execution limits

Each run is bounded by its own agent version's limits (`AgentLimits` in `schemas/agents.py`): `max_steps` (default 10, 1–50), `token_budget` (default 200,000, up to 2,000,000 tokens per run), `timeout_seconds` (default 180, 10–900) and `max_output_tokens` per model turn (default 8,000). The Supervisor's timeout wraps the whole run, **including** time spent in delegated runs, because delegation happens inside the Supervisor's loop. A Supervisor that delegates to several slow specialists should therefore be given a longer timeout than a single specialist. Above all of these sits the organization's monthly token limit from its plan (`services/plans.py`), which stops new model work once reached.

## Permissions during orchestration

Delegation never widens permissions:

- The specialist can use only tools on **its own** allowlist; the Supervisor's tools are not inherited.
- Level 1 and Level 2 actions by the specialist go through the same policy engine and approval gateway.
- All runs act as the **task's creator** in a tenant session, so row-level security confines every read to that person's organization.
- An approval created during a delegated run is executed, if approved, **as the approver**, not as the Supervisor or the specialist (Chapter 11).

## What the evidence shows

> **Internal evidence.** Delegation is covered by `apps/api/tests/integration/test_runtime.py::test_supervisor_delegates_to_specialist`, which uses a scripted provider to make the Supervisor call `delegate_to_agent`, checks that a child run with `depth = 1` and the correct `parent_run_id` is created, and checks that the specialist's answer returns to the Supervisor. The demo organization used for live runs on 2026-12-08 had no Supervisor agent, so **no live delegation** has been observed with a real model.

> **Analysis.** The orchestration design is simple, bounded and auditable, which suits its purpose. Its quality in practice depends on two things the code does not control: how well the Supervisor model writes self-contained sub-task instructions, and how well agent descriptions distinguish the specialists. Both should be measured before relying on the Supervisor for important work. Chapter 28 proposes an evaluation method, and the case studies after Chapter 41 trace a delegated request end to end, marking which steps have been observed live.
