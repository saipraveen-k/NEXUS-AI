"""The agent loop.

One call to ``run_agent`` is one agent run:

    model turn → (tool calls → policy → execute/deny → results) → model turn → … → answer

Guarantees, enforced here rather than by the model:
* Every client tool call passes ``evaluate_tool_call`` (allowlist + action level).
  Level 1/2 actions are never executed without approval; until the approval
  gateway exists they are reported back to the model as "requires approval".
* Tool input is validated against the tool's schema before execution.
* Step, token-budget and wall-clock limits from the agent version are enforced.
* Cancellation is checked before every model turn.
* Only a Supervisor at depth 0 may delegate, and delegated agents cannot delegate.
* Assistant content is appended back to the conversation unchanged.
"""

import asyncio
import json
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import Any

from pydantic import ValidationError

from app.agents.templates import AgentType
from app.ai.prompts import build_system_prompt
from app.ai.provider import (
    GenerationRequest,
    Message,
    ModelProvider,
    ProviderError,
    TokenUsage,
    ToolUse,
    user_text,
)
from app.core.config import Settings
from app.core.errors import AppError
from app.core.logging import get_logger
from app.intelligence.controller import AgentRouter, RoutedAgent, TaskRouter
from app.models.agent import Agent, AgentVersion
from app.models.task import RunStatus
from app.runtime.recorder import Recorder
from app.schemas.agents import AgentLimits
from app.tools.builtin import ToolExecutionError
from app.tools.policy import Decision, OrganizationActionPolicy, evaluate_tool_call
from app.tools.registry import ToolContext, ToolRegistry

logger = get_logger("nexus.runtime")

DELEGATE_TOOL = "delegate_to_agent"
TOOL_TIMEOUT_SECONDS = 30
MAX_TOOL_RESULT_CHARS = 20_000
INVALID_INPUT_PREFIX = "Invalid input:"


class RunFailedError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class RunCancelledError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class AgentSpec:
    """Immutable snapshot of the agent version a run executes."""

    agent_id: uuid.UUID
    name: str
    description: str
    agent_type: AgentType
    version: int
    instructions: str
    model_id: str
    effort: str
    temperature: float | None
    tools: tuple[str, ...]
    limits: AgentLimits
    adaptive: bool = False

    @classmethod
    def from_models(cls, agent: Agent, version: AgentVersion) -> "AgentSpec":
        return cls(
            agent_id=agent.id,
            name=agent.name,
            description=agent.description,
            agent_type=agent.agent_type,
            version=version.version,
            instructions=version.instructions,
            model_id=version.model_id,
            effort=version.effort,
            temperature=version.temperature,
            tools=tuple(version.tools),
            limits=AgentLimits.model_validate(version.limits),
            adaptive=version.routing_mode == "adaptive",
        )


@dataclass
class ExecutionContext:
    provider: ModelProvider
    registry: ToolRegistry
    recorder: Recorder
    org_policy: OrganizationActionPolicy
    organization_id: uuid.UUID
    organization_name: str
    user_id: uuid.UUID
    delegates: dict[str, AgentSpec]
    is_cancelled: Callable[[], Awaitable[bool]]
    settings: Settings | None = None
    task_title: str | None = None
    approval_ttl_hours: int = 24
    # Chooses the model for each agent run. None: every agent calls its configured model directly.
    routing: TaskRouter | None = None


@dataclass(frozen=True, slots=True)
class RunOutcome:
    text: str
    usage: TokenUsage
    model_id: str


def _tool_result(tool_use_id: str, content: str, *, is_error: bool = False) -> dict[str, Any]:
    if len(content) > MAX_TOOL_RESULT_CHARS:
        content = content[:MAX_TOOL_RESULT_CHARS] + "\n[truncated]"
    return {
        "type": "tool_result",
        "tool_use_id": tool_use_id,
        "content": content,
        "is_error": is_error,
    }


def _delegate_tool(delegates: dict[str, AgentSpec]) -> dict[str, Any]:
    roster = "\n".join(f"- {name}: {spec.description}" for name, spec in delegates.items())
    return {
        "name": DELEGATE_TOOL,
        "description": (
            "Hand a well-scoped subtask to a specialist agent in this organization. The agent "
            "works independently with its own tools and returns its answer to you. Give it all "
            "the context it needs; it cannot see this conversation.\nAvailable agents:\n" + roster
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "agent": {"type": "string", "enum": sorted(delegates)},
                "task": {"type": "string", "description": "Complete instructions for the agent."},
            },
            "required": ["agent", "task"],
            "additionalProperties": False,
        },
        "strict": True,
    }


async def run_agent(
    ctx: ExecutionContext,
    spec: AgentSpec,
    input_text: str,
    *,
    history: list[Message] | None = None,
    depth: int = 0,
    parent_run_id: uuid.UUID | None = None,
) -> RunOutcome:
    run_id = await ctx.recorder.start_run(
        agent_id=spec.agent_id,
        agent_name=spec.name,
        agent_version=spec.version,
        model_id=spec.model_id,
        input_text=input_text,
        depth=depth,
        parent_run_id=parent_run_id,
    )
    await ctx.recorder.event(
        "run.started",
        f"{spec.name} started (version {spec.version}, "
        + (
            "adaptive model"
            if ctx.routing is not None and spec.adaptive
            else f"{spec.model_id}, {spec.effort} effort"
        )
        + ")",
        run_id=run_id,
        data={"agent": spec.name, "depth": depth},
    )
    state = _RunState()
    try:
        outcome = await asyncio.wait_for(
            _loop(ctx, spec, run_id, input_text, history or [], depth, state),
            timeout=spec.limits.timeout_seconds,
        )
    except TimeoutError:
        message = f"{spec.name} did not finish within {spec.limits.timeout_seconds}s."
        if state.best is None:
            await _finish_failed(ctx, spec, run_id, state, "agent_timeout", message)
            raise RunFailedError("agent_timeout", message) from None
        outcome = await _keep_best(ctx, run_id, state.best, message)
    except RunCancelledError:
        await ctx.recorder.finish_run(
            run_id,
            status=RunStatus.CANCELLED,
            steps=state.steps,
            usage=state.usage,
            model_id=state.model_id or spec.model_id,
            agent_id=spec.agent_id,
            agent_version=spec.version,
            usage_by_model=state.usage_by_model,
        )
        raise
    except (RunFailedError, AppError) as exc:  # AppError: provider errors, rate limits, budget
        if state.best is None:
            await _finish_failed(ctx, spec, run_id, state, exc.code, exc.message)
            if isinstance(exc, RunFailedError):
                raise
            raise RunFailedError(exc.code, exc.message) from exc
        outcome = await _keep_best(ctx, run_id, state.best, exc.message)

    await ctx.recorder.finish_run(
        run_id,
        status=RunStatus.SUCCEEDED,
        steps=state.steps,
        usage=state.usage,
        model_id=outcome.model_id,
        output=outcome.text,
        stop_reason=state.stop_reason,
        agent_id=spec.agent_id,
        agent_version=spec.version,
        usage_by_model=state.usage_by_model,
    )
    await ctx.recorder.event(
        "run.finished",
        f"{spec.name} finished in {state.steps} {'step' if state.steps == 1 else 'steps'} "
        f"({state.usage.input_tokens:,} input / {state.usage.output_tokens:,} output tokens)",
        run_id=run_id,
        data={
            "steps": state.steps,
            "input_tokens": state.usage.input_tokens,
            "output_tokens": state.usage.output_tokens,
        },
    )
    return outcome


@dataclass
class _RunState:
    steps: int = 0
    usage: TokenUsage = field(default_factory=TokenUsage)
    model_id: str | None = None
    stop_reason: str | None = None
    usage_by_model: dict[str, TokenUsage] = field(default_factory=dict)
    # The best answer so far while a stronger model has another try, and its check score.
    best: RunOutcome | None = None
    best_score: int = -1


async def _keep_best(
    ctx: ExecutionContext, run_id: uuid.UUID, best: RunOutcome, problem: str
) -> RunOutcome:
    """The second attempt failed, so the first model's answer stands."""
    await ctx.recorder.event(
        "run.warning",
        f"The stronger model couldn't finish ({problem}) The first answer was kept.",
        run_id=run_id,
    )
    return best


async def _finish_failed(
    ctx: ExecutionContext,
    spec: AgentSpec,
    run_id: uuid.UUID,
    state: _RunState,
    code: str,
    message: str,
) -> None:
    await ctx.recorder.finish_run(
        run_id,
        status=RunStatus.FAILED,
        steps=state.steps,
        usage=state.usage,
        model_id=state.model_id or spec.model_id,
        error_code=code,
        error_message=message,
        agent_id=spec.agent_id,
        agent_version=spec.version,
        usage_by_model=state.usage_by_model,
    )
    await ctx.recorder.event(
        "run.failed", f"{spec.name} failed: {message}", run_id=run_id, data={"code": code}
    )


async def _loop(
    ctx: ExecutionContext,
    spec: AgentSpec,
    run_id: uuid.UUID,
    input_text: str,
    history: list[Message],
    depth: int,
    state: _RunState,
) -> RunOutcome:
    tools = [
        tool.provider_definition()
        for name in spec.tools
        if (tool := ctx.registry.get(name)) is not None
    ]
    can_delegate = spec.agent_type == AgentType.SUPERVISOR and depth == 0 and bool(ctx.delegates)
    if can_delegate:
        tools.append(_delegate_tool(ctx.delegates))

    system = build_system_prompt(
        organization_name=ctx.organization_name,
        agent_name=spec.name,
        instructions=spec.instructions,
    )
    messages: list[Message] = [*history, user_text(input_text)]
    router = await _start_routing(
        ctx, spec, run_id, input_text, system, messages, tools, can_delegate
    )

    while state.steps < spec.limits.max_steps:
        if await ctx.is_cancelled():
            raise RunCancelledError
        state.steps += 1
        if router is not None:
            result = await router.generate(system=system, messages=messages, tools=tools)
        else:
            result = await ctx.provider.generate(
                GenerationRequest(
                    model_id=spec.model_id,
                    system=system,
                    messages=messages,
                    max_output_tokens=spec.limits.max_output_tokens,
                    effort=spec.effort,  # type: ignore[arg-type]  # validated when saved
                    temperature=spec.temperature,
                    tools=tools,
                )
            )
        state.usage = state.usage + result.usage
        state.usage_by_model[result.model_id] = (
            state.usage_by_model.get(result.model_id, TokenUsage()) + result.usage
        )
        state.model_id = result.model_id
        state.stop_reason = result.stop_reason
        await ctx.recorder.event(
            "model.turn",
            f"{spec.name} · step {state.steps}: "
            + (
                f"requested {len(result.tool_uses)} tool call(s)"
                if result.tool_uses
                else "responded"
            ),
            run_id=run_id,
            data={
                "step": state.steps,
                "stop_reason": result.stop_reason,
                "model": result.model_id,
                "fallback_used": result.fallback_used,
                "input_tokens": result.usage.input_tokens,
                "output_tokens": result.usage.output_tokens,
            },
        )
        for server_use in result.server_tool_uses:
            await ctx.recorder.event(
                "tool.server",
                f"{spec.name} used {server_use.name.replace('_', ' ')}"
                + (f": {server_use.input.get('query')}" if server_use.input.get("query") else ""),
                run_id=run_id,
                data={"tool": server_use.name, "input": server_use.input},
            )
        if result.fallback_used:
            await ctx.recorder.event(
                "model.fallback",
                f"The primary model declined; {result.model_id} answered instead.",
                run_id=run_id,
            )
        if state.usage.total > spec.limits.token_budget:
            raise RunFailedError(
                "token_budget_exceeded",
                f"{spec.name} exceeded its token budget of {spec.limits.token_budget:,}.",
            )

        if result.stop_reason == "pause_turn":
            # Server-side tool loop paused: resend as-is and the provider resumes.
            messages.append({"role": "assistant", "content": result.content})
            continue

        if result.stop_reason == "tool_use" and result.tool_uses:
            messages.append({"role": "assistant", "content": result.content})
            tool_results = [
                await _handle_tool_use(ctx, spec, run_id, tool_use, depth)
                for tool_use in result.tool_uses
            ]
            messages.append({"role": "user", "content": tool_results})
            if router is not None:
                invalid = [
                    r["is_error"] and r["content"].startswith(INVALID_INPUT_PREFIX)
                    for r in tool_results
                ]
                await router.tools_finished(messages, all_invalid=all(invalid))
            continue

        if result.stop_reason == "refusal":
            raise RunFailedError(
                "refused",
                "The model declined this request"
                + (f" ({result.refusal_category})." if result.refusal_category else "."),
            )
        if result.stop_reason == "max_tokens":
            await ctx.recorder.event(
                "run.warning",
                f"{spec.name}'s answer was cut off at its output limit "
                f"({spec.limits.max_output_tokens:,} tokens).",
                run_id=run_id,
            )
        outcome = RunOutcome(text=result.text, usage=state.usage, model_id=result.model_id)
        if router is None:
            return outcome
        # Of two answers, the later (stronger) model's wins a tie.
        if router.score >= state.best_score:
            best_so_far, best_score = outcome, router.score
        else:
            assert state.best is not None  # noqa: S101 - best_score is only set with it
            best_so_far, best_score = state.best, state.best_score
        if not await router.wants_another_try(messages):
            return replace(best_so_far, usage=state.usage)
        if best_so_far.text.strip():
            state.best, state.best_score = best_so_far, best_score

    raise RunFailedError(
        "max_steps_exceeded",
        f"{spec.name} used all {spec.limits.max_steps} steps without finishing.",
    )


async def _start_routing(
    ctx: ExecutionContext,
    spec: AgentSpec,
    run_id: uuid.UUID,
    input_text: str,
    system: str,
    messages: list[Message],
    tools: list[dict[str, Any]],
    can_delegate: bool,
) -> AgentRouter | None:
    if ctx.routing is None:
        return None

    async def emit(type_: str, message: str, data: dict[str, Any]) -> None:
        await ctx.recorder.event(type_, message, run_id=run_id, data=data)

    levels = [int(tool.level) for name in spec.tools if (tool := ctx.registry.get(name))]
    return await ctx.routing.start(
        RoutedAgent(
            name=spec.name,
            agent_type=spec.agent_type.value,
            model_id=spec.model_id,
            effort=spec.effort,
            temperature=spec.temperature,
            tools=spec.tools,
            max_output_tokens=spec.limits.max_output_tokens,
            max_steps=spec.limits.max_steps,
            adaptive=spec.adaptive,
            max_tool_level=max(levels, default=0),
            can_delegate=can_delegate,
        ),
        text=input_text,
        system=system,
        messages=messages,
        tools=tools,
        run_id=run_id,
        emit=emit,
    )


async def _handle_tool_use(
    ctx: ExecutionContext, spec: AgentSpec, run_id: uuid.UUID, tool_use: ToolUse, depth: int
) -> dict[str, Any]:
    started = datetime.now(UTC)

    if tool_use.name == DELEGATE_TOOL:
        return await _delegate(ctx, spec, run_id, tool_use, depth, started)

    tool = ctx.registry.by_provider_name(tool_use.name)
    tool_name = tool.name if tool else tool_use.name
    decision = evaluate_tool_call(
        tool_name=tool_name,
        allowed_tools=list(spec.tools),
        registry=ctx.registry,
        org_policy=ctx.org_policy,
    )
    level = int(decision.level) if decision.level is not None else None
    title = tool.title if tool else tool_name

    if decision.decision == Decision.DENY:
        await ctx.recorder.tool_call(
            run_id=run_id,
            tool_name=tool_name,
            level=level,
            decision=decision.decision.value,
            status="denied",
            tool_input=tool_use.input,
            error=decision.reason,
            started_at=started,
        )
        await ctx.recorder.event(
            "tool.denied",
            f"Blocked {title}: {decision.reason}",
            run_id=run_id,
            data={"tool": tool_name, "reason": decision.reason},
        )
        return _tool_result(tool_use.id, f"Not permitted: {decision.reason}", is_error=True)

    assert tool is not None and tool.kind == "client" and tool.handler and tool.input_model  # noqa: S101,PT018
    try:
        args = tool.input_model.model_validate(tool_use.input)
    except ValidationError as exc:
        error = f"{INVALID_INPUT_PREFIX} {exc.errors()[0].get('msg', 'validation failed')}"
        await ctx.recorder.tool_call(
            run_id=run_id,
            tool_name=tool_name,
            level=level,
            decision=decision.decision.value,
            status="failed",
            tool_input=tool_use.input,
            error=error,
            started_at=started,
        )
        return _tool_result(tool_use.id, error, is_error=True)

    if decision.decision == Decision.REQUIRE_APPROVAL:
        payload = args.model_dump(mode="json")
        summary = tool.summarize(args) if tool.summarize else title
        approval_id = await ctx.recorder.create_approval(
            run_id=run_id,
            agent_id=spec.agent_id,
            agent_name=spec.name,
            tool_name=tool_name,
            level=level or 2,
            title=summary,
            context=ctx.task_title,
            payload=payload,
            ttl_hours=ctx.approval_ttl_hours,
        )
        await ctx.recorder.tool_call(
            run_id=run_id,
            tool_name=tool_name,
            level=level,
            decision=decision.decision.value,
            status="approval_required",
            tool_input=payload,
            output={"approval_id": str(approval_id)},
            error=decision.reason,
            started_at=started,
        )
        await ctx.recorder.event(
            "approval.required",
            f"Approval requested: {summary}",
            run_id=run_id,
            data={"tool": tool_name, "level": level, "approval_id": str(approval_id)},
        )
        return _tool_result(
            tool_use.id,
            f"Submitted for human approval (request {approval_id}). It has NOT been performed "
            "and will run only if a person approves it. Tell the user it is awaiting approval.",
        )

    try:
        async with ctx.recorder.session() as session:
            output = await asyncio.wait_for(
                tool.handler(
                    ToolContext(
                        session=session,
                        organization_id=ctx.organization_id,
                        user_id=ctx.user_id,
                        settings=ctx.settings,
                        task_id=ctx.recorder.task_id,
                        agent_name=spec.name,
                    ),
                    args,
                ),
                timeout=TOOL_TIMEOUT_SECONDS,
            )
    except Exception as exc:
        logger.warning("runtime.tool_failed", tool=tool_name, error_type=type(exc).__name__)
        if isinstance(exc, (ToolExecutionError, AppError)):
            error = getattr(exc, "message", None) or str(exc)
        elif isinstance(exc, TimeoutError):
            error = "The tool timed out."
        else:
            error = "The tool failed to run."
        await ctx.recorder.tool_call(
            run_id=run_id,
            tool_name=tool_name,
            level=level,
            decision="allow",
            status="failed",
            tool_input=tool_use.input,
            error=error,
            started_at=started,
        )
        await ctx.recorder.event(
            "tool.failed", f"{title} failed", run_id=run_id, data={"tool": tool_name}
        )
        return _tool_result(tool_use.id, error, is_error=True)

    await ctx.recorder.tool_call(
        run_id=run_id,
        tool_name=tool_name,
        level=level,
        decision="allow",
        status="completed",
        tool_input=tool_use.input,
        output=output,
        started_at=started,
    )
    await ctx.recorder.event(
        "tool.call",
        f"{spec.name} used {title}",
        run_id=run_id,
        data={"tool": tool_name, "level": level},
    )
    return _tool_result(tool_use.id, json.dumps(output, default=str))


async def _delegate(
    ctx: ExecutionContext,
    spec: AgentSpec,
    run_id: uuid.UUID,
    tool_use: ToolUse,
    depth: int,
    started: datetime,
) -> dict[str, Any]:
    target_name = str(tool_use.input.get("agent", ""))
    subtask = str(tool_use.input.get("task", "")).strip()
    target = ctx.delegates.get(target_name)
    if spec.agent_type != AgentType.SUPERVISOR or depth != 0 or target is None or not subtask:
        reason = "Delegation is not available here." if target is not None else "Unknown agent."
        await ctx.recorder.tool_call(
            run_id=run_id,
            tool_name=DELEGATE_TOOL,
            level=0,
            decision="deny",
            status="denied",
            tool_input=tool_use.input,
            error=reason,
            started_at=started,
        )
        return _tool_result(tool_use.id, reason, is_error=True)

    await ctx.recorder.event(
        "delegation.started",
        f"{spec.name} delegated to {target.name}: {subtask}",
        run_id=run_id,
        data={"agent": target.name, "task": subtask[:2000]},
    )
    try:
        child = await run_agent(ctx, target, subtask, depth=depth + 1, parent_run_id=run_id)
    except RunFailedError as exc:
        await ctx.recorder.tool_call(
            run_id=run_id,
            tool_name=DELEGATE_TOOL,
            level=0,
            decision="allow",
            status="failed",
            tool_input=tool_use.input,
            error=exc.message,
            started_at=started,
        )
        await ctx.recorder.event(
            "delegation.failed",
            f"{target.name} could not complete the subtask: {exc.message}",
            run_id=run_id,
            data={"agent": target.name, "code": exc.code},
        )
        return _tool_result(tool_use.id, f"{target.name} failed: {exc.message}", is_error=True)
    except ProviderError as exc:  # pragma: no cover - run_agent converts these
        return _tool_result(tool_use.id, exc.message, is_error=True)

    await ctx.recorder.tool_call(
        run_id=run_id,
        tool_name=DELEGATE_TOOL,
        level=0,
        decision="allow",
        status="completed",
        tool_input=tool_use.input,
        output={"agent": target.name, "chars": len(child.text)},
        started_at=started,
    )
    await ctx.recorder.event(
        "delegation.finished",
        f"{target.name} returned its result to {spec.name}",
        run_id=run_id,
        data={"agent": target.name},
    )
    return _tool_result(tool_use.id, child.text or "(no answer)")
