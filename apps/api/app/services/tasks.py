"""Task submission and reading. All functions take a tenant session for the organization."""

import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.templates import AgentType
from app.core.errors import AppError, ConflictError, ForbiddenError, NotFoundError
from app.models.agent import Agent, AgentStatus
from app.models.organization import MembershipRole
from app.models.task import AgentRun, RunEvent, Task, TaskStatus, ToolCall
from app.models.user import User
from app.schemas.tasks import (
    ConversationOut,
    PersonRef,
    RunDetail,
    RunEventOut,
    RunOut,
    TaskCreate,
    TaskDetail,
    TaskOut,
    TaskPage,
    TaskStats,
    ToolCallOut,
)
from app.services import audit, plans
from app.services.audit_logs import decode_cursor, encode_cursor

if TYPE_CHECKING:
    from app.api.deps import OrgContext, RequestContext


class NoAgentError(AppError):
    status_code = 409
    code = "no_agent"


def _title(text: str) -> str:
    first_line = text.strip().splitlines()[0] if text.strip() else "Untitled task"
    return first_line if len(first_line) <= 120 else first_line[:119] + "…"


async def _to_out(session: AsyncSession, tasks: list[Task]) -> list[TaskOut]:
    agent_ids = {t.agent_id for t in tasks if t.agent_id}
    user_ids = {t.created_by_id for t in tasks if t.created_by_id}
    agents = (
        dict(
            (
                await session.execute(select(Agent.id, Agent.name).where(Agent.id.in_(agent_ids)))
            ).all()
        )
        if agent_ids
        else {}
    )
    users = (
        dict(
            (
                await session.execute(select(User.id, User.full_name).where(User.id.in_(user_ids)))
            ).all()
        )
        if user_ids
        else {}
    )
    return [
        TaskOut(
            id=t.id,
            conversation_id=t.conversation_id,
            follow_up_of_id=t.follow_up_of_id,
            title=t.title,
            input=t.input,
            status=t.status,
            result=t.result,
            error_code=t.error_code,
            error_message=t.error_message,
            agent_id=t.agent_id,
            agent_name=agents.get(t.agent_id) if t.agent_id else None,
            created_by=PersonRef(id=t.created_by_id, full_name=users[t.created_by_id])
            if t.created_by_id in users
            else None,
            input_tokens=t.input_tokens,
            output_tokens=t.output_tokens,
            cancel_requested=t.cancel_requested_at is not None,
            workflow_run_id=t.workflow_run_id,
            created_at=t.created_at,
            started_at=t.started_at,
            finished_at=t.finished_at,
        )
        for t in tasks
    ]


async def _get(session: AsyncSession, task_id: uuid.UUID) -> Task:
    task = await session.scalar(select(Task).where(Task.id == task_id))
    if task is None:
        raise NotFoundError("Task not found.")
    return task


async def _resolve_agent(session: AsyncSession, agent_id: uuid.UUID | None) -> Agent:
    if agent_id is not None:
        agent = await session.scalar(select(Agent).where(Agent.id == agent_id))
        if agent is None:
            raise NotFoundError("Agent not found.")
        if agent.status != AgentStatus.ACTIVE:
            raise ConflictError(f"{agent.name} is disabled. Enable it on the Agents page.")
        return agent
    supervisor = await session.scalar(
        select(Agent)
        .where(Agent.agent_type == AgentType.SUPERVISOR, Agent.status == AgentStatus.ACTIVE)
        .order_by(Agent.created_at)
        .limit(1)
    )
    if supervisor is None:
        raise NoAgentError(
            "No active Supervisor agent. Add the Supervisor on the Agents page, or choose an agent."
        )
    return supervisor


async def create_task(
    session: AsyncSession,
    *,
    org: "OrgContext",
    data: TaskCreate,
    ctx: "RequestContext",
    commit: bool = True,
) -> TaskOut:
    """Queue a task. ``commit=False`` leaves the transaction open so a caller can save
    related rows atomically with it (the worker only sees the task once it is committed)."""
    task_id = uuid.uuid4()
    conversation_id = task_id
    agent_id = data.agent_id
    if data.follow_up_of is not None:
        previous = await _get(session, data.follow_up_of)
        conversation_id = previous.conversation_id
        agent_id = agent_id or previous.agent_id
    agent = await _resolve_agent(session, agent_id)
    await plans.require_tokens(session, org.organization_id)

    task = Task(
        id=task_id,
        organization_id=org.organization_id,
        conversation_id=conversation_id,
        follow_up_of_id=data.follow_up_of,
        created_by_id=org.principal.user_id,
        agent_id=agent.id,
        title=_title(data.input),
        input=data.input,
        status=TaskStatus.QUEUED,
        input_tokens=0,
        output_tokens=0,
    )
    session.add(task)
    await session.flush()
    audit.record(
        session,
        action="task.created",
        ctx=ctx,
        actor_user_id=org.principal.user_id,
        organization_id=org.organization_id,
        resource_type="task",
        resource_id=task.id,
        details={
            "agent": agent.name,
            "input_chars": len(data.input),
            "follow_up": data.follow_up_of is not None,
        },
    )
    if commit:
        await session.commit()
    else:
        await session.flush()
    return (await _to_out(session, [task]))[0]


async def list_tasks(
    session: AsyncSession,
    *,
    limit: int,
    cursor: str | None,
    status: TaskStatus | None,
    conversation_id: uuid.UUID | None,
) -> TaskPage:
    query = select(Task).order_by(Task.created_at.desc(), Task.id.desc()).limit(limit + 1)
    if status is not None:
        query = query.where(Task.status == status)
    if conversation_id is not None:
        query = query.where(Task.conversation_id == conversation_id)
    if cursor:
        created_at, task_id = decode_cursor(cursor)
        query = query.where(
            or_(
                Task.created_at < created_at, and_(Task.created_at == created_at, Task.id < task_id)
            )
        )
    rows = list((await session.scalars(query)).all())
    page = rows[:limit]
    next_cursor = encode_cursor(page[-1].created_at, page[-1].id) if len(rows) > limit else None
    return TaskPage(items=await _to_out(session, page), next_cursor=next_cursor)


async def list_conversations(session: AsyncSession, *, limit: int) -> list[ConversationOut]:
    latest = (
        select(
            Task.conversation_id,
            func.count().label("task_count"),
            func.max(Task.created_at).label("last_activity_at"),
        )
        .group_by(Task.conversation_id)
        .order_by(func.max(Task.created_at).desc())
        .limit(limit)
        .subquery()
    )
    rows = (await session.execute(select(latest))).all()
    result: list[ConversationOut] = []
    for conversation_id, task_count, last_activity_at in rows:
        first = await session.scalar(
            select(Task.title).where(Task.id == conversation_id)
        ) or await session.scalar(
            select(Task.title)
            .where(Task.conversation_id == conversation_id)
            .order_by(Task.created_at)
        )
        last_status = await session.scalar(
            select(Task.status)
            .where(Task.conversation_id == conversation_id)
            .order_by(Task.created_at.desc())
            .limit(1)
        )
        result.append(
            ConversationOut(
                conversation_id=conversation_id,
                title=first or "Untitled task",
                task_count=task_count,
                last_status=last_status or TaskStatus.QUEUED,
                last_activity_at=last_activity_at,
            )
        )
    return result


async def get_task(session: AsyncSession, task_id: uuid.UUID) -> TaskDetail:
    task = await _get(session, task_id)
    runs = (
        await session.scalars(
            select(AgentRun).where(AgentRun.task_id == task.id).order_by(AgentRun.started_at)
        )
    ).all()
    base = (await _to_out(session, [task]))[0]
    return TaskDetail(**base.model_dump(), runs=[RunOut.model_validate(r) for r in runs])


async def timeline(
    session: AsyncSession, task_id: uuid.UUID, *, after_seq: int
) -> list[RunEventOut]:
    await _get(session, task_id)
    events = (
        await session.scalars(
            select(RunEvent)
            .where(RunEvent.task_id == task_id, RunEvent.seq > after_seq)
            .order_by(RunEvent.seq)
            .limit(500)
        )
    ).all()
    return [RunEventOut.model_validate(e) for e in events]


async def cancel_task(
    session: AsyncSession, *, task_id: uuid.UUID, org: "OrgContext", ctx: "RequestContext"
) -> TaskOut:
    task = await _get(session, task_id)
    if task.created_by_id != org.principal.user_id and not org.role.at_least(MembershipRole.ADMIN):
        raise ForbiddenError("Only the person who started a task, or an admin, can cancel it.")
    if task.status.terminal:
        raise ConflictError(f"This task already {task.status.value}.")
    now = datetime.now(UTC)
    task.cancel_requested_at = now
    if task.status == TaskStatus.QUEUED:
        task.status = TaskStatus.CANCELLED
        task.finished_at = now
    audit.record(
        session,
        action="task.cancelled",
        ctx=ctx,
        actor_user_id=org.principal.user_id,
        organization_id=org.organization_id,
        resource_type="task",
        resource_id=task.id,
        details={"was": "queued" if task.status == TaskStatus.CANCELLED else "running"},
    )
    await session.commit()
    return (await _to_out(session, [task]))[0]


async def retry_task(
    session: AsyncSession, *, task_id: uuid.UUID, org: "OrgContext", ctx: "RequestContext"
) -> TaskOut:
    original = await _get(session, task_id)
    if original.status not in (TaskStatus.FAILED, TaskStatus.CANCELLED):
        raise ConflictError("Only failed or cancelled tasks can be retried.")
    return await create_task(
        session,
        org=org,
        data=TaskCreate(
            input=original.input,
            agent_id=original.agent_id,
            follow_up_of=original.follow_up_of_id,
        ),
        ctx=ctx,
    )


async def list_runs(
    session: AsyncSession, *, task_id: uuid.UUID | None, limit: int
) -> list[RunOut]:
    query = select(AgentRun).order_by(AgentRun.started_at.desc()).limit(limit)
    if task_id is not None:
        query = query.where(AgentRun.task_id == task_id)
    return [RunOut.model_validate(r) for r in (await session.scalars(query)).all()]


async def get_run(session: AsyncSession, run_id: uuid.UUID) -> RunDetail:
    run = await session.scalar(select(AgentRun).where(AgentRun.id == run_id))
    if run is None:
        raise NotFoundError("Run not found.")
    calls = (
        await session.scalars(
            select(ToolCall).where(ToolCall.run_id == run.id).order_by(ToolCall.started_at)
        )
    ).all()
    return RunDetail(
        **RunOut.model_validate(run).model_dump(),
        tool_calls=[ToolCallOut.model_validate(c) for c in calls],
    )


async def run_events(session: AsyncSession, run_id: uuid.UUID) -> list[RunEventOut]:
    run = await session.scalar(select(AgentRun.id).where(AgentRun.id == run_id))
    if run is None:
        raise NotFoundError("Run not found.")
    events = (
        await session.scalars(
            select(RunEvent).where(RunEvent.run_id == run_id).order_by(RunEvent.seq)
        )
    ).all()
    return [RunEventOut.model_validate(e) for e in events]


async def task_stats(session: AsyncSession) -> TaskStats:
    rows = (await session.execute(select(Task.status, func.count()).group_by(Task.status))).all()
    counts = {status.value: 0 for status in TaskStatus}
    for status, count in rows:
        counts[status.value] = int(count)
    return TaskStats(**counts)
