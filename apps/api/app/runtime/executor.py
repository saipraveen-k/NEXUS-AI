"""Executes one claimed task end to end and records its outcome."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.agents.templates import AgentType
from app.ai.provider import Message, ModelProvider
from app.core.config import Settings
from app.core.logging import get_logger
from app.db.session import system_session
from app.intelligence.controller import TaskRouter
from app.intelligence.failover import CircuitBreaker, MemoryCircuitBreaker
from app.intelligence.store import RoutingStore
from app.models.agent import Agent, AgentStatus, AgentVersion
from app.models.organization import Organization
from app.models.task import AgentRun, Task, TaskStatus
from app.runtime.engine import (
    AgentSpec,
    ExecutionContext,
    RunCancelledError,
    RunFailedError,
    run_agent,
)
from app.runtime.recorder import Recorder
from app.schemas.organizations import OrganizationPolicy
from app.services import plans
from app.tools.policy import OrganizationActionPolicy
from app.tools.registry import ToolRegistry

logger = get_logger("nexus.executor")

HISTORY_TURNS = 10


async def _load_spec(session: AsyncSession, agent: Agent) -> AgentSpec:
    version = await session.scalar(
        select(AgentVersion).where(
            AgentVersion.agent_id == agent.id, AgentVersion.version == agent.current_version
        )
    )
    assert version is not None  # noqa: S101 - guaranteed by constraints
    return AgentSpec.from_models(agent, version)


async def _conversation_history(session: AsyncSession, task: Task) -> list[Message]:
    earlier = (
        await session.scalars(
            select(Task)
            .where(
                Task.conversation_id == task.conversation_id,
                Task.id != task.id,
                Task.created_at < task.created_at,
                Task.status == TaskStatus.SUCCEEDED,
            )
            .order_by(Task.created_at.desc())
            .limit(HISTORY_TURNS)
        )
    ).all()
    history: list[Message] = []
    for previous in reversed(earlier):
        history.append({"role": "user", "content": previous.input})
        history.append({"role": "assistant", "content": previous.result or "(no answer)"})
    return history


async def execute_task(
    task_id: uuid.UUID,
    *,
    factory: async_sessionmaker[AsyncSession],
    provider: ModelProvider,
    registry: ToolRegistry,
    settings: Settings | None = None,
    breaker: CircuitBreaker | None = None,
) -> TaskStatus:
    async with system_session(factory) as session:
        task = await session.scalar(select(Task).where(Task.id == task_id))
    if task is None or task.created_by_id is None:
        return await _finish_without_user(factory, task_id)

    recorder = Recorder(
        factory, task_id=task.id, organization_id=task.organization_id, user_id=task.created_by_id
    )

    async with recorder.session() as session:
        org_row = (
            await session.execute(
                select(Organization.name, Organization.settings).where(
                    Organization.id == task.organization_id
                )
            )
        ).one_or_none()
        org_name = org_row[0] if org_row else None
        policy = OrganizationPolicy.model_validate((org_row[1] if org_row else None) or {})
        agent = (
            await session.scalar(select(Agent).where(Agent.id == task.agent_id))
            if task.agent_id
            else None
        )
        if agent is None or agent.status != AgentStatus.ACTIVE or org_name is None:
            spec = None
        else:
            spec = await _load_spec(session, agent)
        delegates: dict[str, AgentSpec] = {}
        if spec is not None and spec.agent_type == AgentType.SUPERVISOR:
            for other in (
                await session.scalars(
                    select(Agent).where(
                        Agent.status == AgentStatus.ACTIVE,
                        Agent.agent_type != AgentType.SUPERVISOR,
                    )
                )
            ).all():
                delegates[other.name] = await _load_spec(session, other)
        history = await _conversation_history(session, task)

    if spec is None:
        await recorder.event("task.failed", "The selected agent is missing or disabled.")
        return await _finalize(
            recorder,
            TaskStatus.FAILED,
            error=("agent_unavailable", "The selected agent is missing or disabled."),
        )
    # Queued work (including scheduled and triggered workflow steps) also stops at the limit.
    async with recorder.session() as session:
        try:
            await plans.require_tokens(session, task.organization_id)
        except plans.PlanLimitError as exc:
            limit_error: plans.PlanLimitError | None = exc
        else:
            limit_error = None
    if limit_error is not None:
        await recorder.event("task.failed", limit_error.message, data={"code": limit_error.code})
        return await _finalize(
            recorder, TaskStatus.FAILED, error=(limit_error.code, limit_error.message)
        )

    async def is_cancelled() -> bool:
        async with recorder.session() as s:
            return (
                await s.scalar(select(Task.cancel_requested_at).where(Task.id == task_id))
            ) is not None

    routing: TaskRouter | None = None
    if settings is None or settings.naie_enabled:
        routing = await TaskRouter.create(
            provider=provider,
            store=RoutingStore(
                recorder.session, organization_id=task.organization_id, task_id=task.id
            ),
            breaker=breaker or MemoryCircuitBreaker(),
            gemini_tier=settings.gemini_billing_tier if settings else "free",
        )

    ctx = ExecutionContext(
        routing=routing,
        provider=provider,
        registry=registry,
        recorder=recorder,
        org_policy=OrganizationActionPolicy(auto_execute_level_1=policy.auto_execute_level_1),
        settings=settings,
        task_title=task.title,
        approval_ttl_hours=policy.approval_ttl_hours,
        organization_id=task.organization_id,
        organization_name=org_name or "",
        user_id=task.created_by_id,
        delegates=delegates,
        is_cancelled=is_cancelled,
    )
    await recorder.event(
        "task.started",
        f"{spec.name} picked up the task"
        + (f" with {len(delegates)} specialist agents available" if delegates else ""),
        data={"agent": spec.name, "delegates": sorted(delegates)},
    )

    try:
        outcome = await run_agent(ctx, spec, task.input, history=history)
    except RunCancelledError:
        await recorder.event("task.cancelled", "Task cancelled")
        return await _finalize(recorder, TaskStatus.CANCELLED)
    except RunFailedError as exc:
        await recorder.event("task.failed", exc.message, data={"code": exc.code})
        return await _finalize(recorder, TaskStatus.FAILED, error=(exc.code, exc.message))
    except Exception:
        logger.exception("executor.unexpected_error", task_id=str(task_id))
        message = "An unexpected error stopped this task."
        await recorder.event("task.failed", message, data={"code": "internal_error"})
        return await _finalize(recorder, TaskStatus.FAILED, error=("internal_error", message))

    await recorder.event("task.succeeded", "Task completed")
    return await _finalize(recorder, TaskStatus.SUCCEEDED, result=outcome.text)


async def _finalize(
    recorder: Recorder,
    status: TaskStatus,
    *,
    result: str | None = None,
    error: tuple[str, str] | None = None,
) -> TaskStatus:
    async with recorder.session() as session:
        totals = (
            await session.execute(
                select(
                    func.coalesce(func.sum(AgentRun.input_tokens), 0),
                    func.coalesce(func.sum(AgentRun.output_tokens), 0),
                ).where(AgentRun.task_id == recorder.task_id)
            )
        ).one()
        await session.execute(
            update(Task)
            .where(Task.id == recorder.task_id)
            .values(
                status=status,
                result=result,
                error_code=error[0] if error else None,
                error_message=error[1][:500] if error else None,
                input_tokens=int(totals[0]),
                output_tokens=int(totals[1]),
                finished_at=datetime.now(UTC),
                lease_expires_at=None,
            )
        )
        await session.commit()
    return status


async def _finish_without_user(
    factory: async_sessionmaker[AsyncSession], task_id: uuid.UUID
) -> TaskStatus:
    """The creator was deleted: no identity to act as, so the task cannot run."""
    async with system_session(factory) as session:
        await session.execute(
            update(Task)
            .where(Task.id == task_id)
            .values(
                status=TaskStatus.FAILED,
                error_code="creator_missing",
                error_message="The person who created this task no longer exists.",
                finished_at=datetime.now(UTC),
                lease_expires_at=None,
            )
        )
        await session.commit()
    return TaskStatus.FAILED
