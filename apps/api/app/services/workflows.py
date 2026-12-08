"""Workflow definitions and runs. Functions take a tenant session for the organization,
except ``trigger_from_hook``, which authenticates an inbound webhook by its secret token
and runs on the system path for the workflow it identifies."""

import json
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import ConflictError, ForbiddenError, NotFoundError
from app.core.security import hash_token
from app.models.agent import Agent, AgentStatus
from app.models.organization import Membership, MembershipRole
from app.models.task import Task, TaskStatus
from app.models.user import User
from app.models.workflow import (
    Workflow,
    WorkflowRun,
    WorkflowRunStatus,
    WorkflowStatus,
    WorkflowTrigger,
)
from app.schemas.tasks import PersonRef
from app.schemas.workflows import (
    TriggerConfig,
    WorkflowCreate,
    WorkflowOut,
    WorkflowRunDetail,
    WorkflowRunOut,
    WorkflowRunStep,
    WorkflowStep,
    WorkflowUpdate,
    check_trigger,
)
from app.services import audit, plans

if TYPE_CHECKING:
    from app.api.deps import OrgContext, RequestContext

MAX_PAYLOAD_BYTES = 16_384
MAX_CONCURRENT_EVENT_RUNS = 5


def _hook_url(settings: Settings, token: str) -> str:
    return f"{settings.public_api_url.rstrip('/')}/api/v1/hooks/workflows/{token}"


def _new_hook_token() -> tuple[str, str]:
    token = secrets.token_urlsafe(32)
    return token, hash_token(token)


async def _people(session: AsyncSession, ids: set[uuid.UUID | None]) -> dict[uuid.UUID, str]:
    wanted = {i for i in ids if i}
    if not wanted:
        return {}
    rows = (await session.execute(select(User.id, User.full_name).where(User.id.in_(wanted)))).all()
    return dict(rows)


def _person(people: dict[uuid.UUID, str], user_id: uuid.UUID | None) -> PersonRef | None:
    return PersonRef(id=user_id, full_name=people[user_id]) if user_id in people else None


async def _to_out(
    session: AsyncSession, workflows: list[Workflow], hook_url: str | None = None
) -> list[WorkflowOut]:
    ids = [w.id for w in workflows]
    last: dict[uuid.UUID, tuple[datetime, WorkflowRunStatus]] = {}
    if ids:
        latest = (
            select(
                WorkflowRun.workflow_id,
                WorkflowRun.created_at,
                WorkflowRun.status,
                func.row_number()
                .over(partition_by=WorkflowRun.workflow_id, order_by=WorkflowRun.created_at.desc())
                .label("rn"),
            )
            .where(WorkflowRun.workflow_id.in_(ids))
            .subquery()
        )
        for workflow_id, created_at, status in (
            await session.execute(
                select(latest.c.workflow_id, latest.c.created_at, latest.c.status).where(
                    latest.c.rn == 1
                )
            )
        ).all():
            last[workflow_id] = (created_at, status)
    people = await _people(session, {w.created_by_id for w in workflows})
    return [
        WorkflowOut(
            id=w.id,
            name=w.name,
            description=w.description,
            status=w.status,
            trigger_type=w.trigger_type,
            schedule_interval_minutes=w.schedule_interval_minutes,
            next_run_at=w.next_run_at
            if w.trigger_type == WorkflowTrigger.SCHEDULE and w.status == WorkflowStatus.ACTIVE
            else None,
            has_hook=w.hook_token_hash is not None,
            trigger_config=TriggerConfig.model_validate(w.trigger_config)
            if w.trigger_config
            else None,
            last_polled_at=w.last_polled_at,
            poll_error=w.poll_error,
            steps=[WorkflowStep.model_validate(s) for s in w.steps],
            version=w.version,
            created_by=_person(people, w.created_by_id),
            last_run_at=last[w.id][0] if w.id in last else None,
            last_run_status=last[w.id][1] if w.id in last else None,
            created_at=w.created_at,
            updated_at=w.updated_at,
            hook_url=hook_url,
        )
        for w in workflows
    ]


async def _get(session: AsyncSession, workflow_id: uuid.UUID) -> Workflow:
    workflow = await session.scalar(select(Workflow).where(Workflow.id == workflow_id))
    if workflow is None:
        raise NotFoundError("Workflow not found.")
    return workflow


async def _validate_agents(session: AsyncSession, steps: list[WorkflowStep]) -> None:
    """Every step must name an active agent of this organization (RLS confines the lookup)."""
    ids = {s.agent_id for s in steps}
    found = dict(
        (await session.execute(select(Agent.id, Agent.status).where(Agent.id.in_(ids)))).all()
    )
    for index, step in enumerate(steps, start=1):
        status = found.get(step.agent_id)
        if status is None:
            raise NotFoundError(f'Step {index} ("{step.name}") uses an agent that does not exist.')
        if status != AgentStatus.ACTIVE:
            raise ConflictError(
                f'Step {index} ("{step.name}") uses a disabled agent. Enable it on the Agents page.'
            )


async def _name_taken(session: AsyncSession, name: str, exclude: uuid.UUID | None = None) -> bool:
    query = select(Workflow.id).where(func.lower(Workflow.name) == name.lower())
    if exclude is not None:
        query = query.where(Workflow.id != exclude)
    return await session.scalar(query) is not None


def _dump_steps(steps: list[WorkflowStep]) -> list[dict[str, Any]]:
    return [s.model_dump(mode="json") for s in steps]


async def list_workflows(session: AsyncSession) -> list[WorkflowOut]:
    rows = list((await session.scalars(select(Workflow).order_by(Workflow.name))).all())
    return await _to_out(session, rows)


async def get_workflow(session: AsyncSession, workflow_id: uuid.UUID) -> WorkflowOut:
    return (await _to_out(session, [await _get(session, workflow_id)]))[0]


def inbound_baseline(config: TriggerConfig, now: datetime) -> str:
    """Cursor meaning "only items after now": epoch ms for email, a Slack ts for Slack."""
    if config.provider == "slack":
        return f"{now.timestamp():.6f}"
    return str(int(now.timestamp() * 1000))


async def create_workflow(
    session: AsyncSession,
    *,
    org: "OrgContext",
    data: WorkflowCreate,
    settings: Settings,
    ctx: "RequestContext",
) -> WorkflowOut:
    if await _name_taken(session, data.name):
        raise ConflictError("A workflow with this name already exists.")
    await _validate_agents(session, data.steps)
    await plans.require_room(session, org.organization_id, "workflows")
    token, token_hash = (
        _new_hook_token() if data.trigger_type == WorkflowTrigger.EVENT else (None, None)
    )
    now = datetime.now(UTC)
    workflow = Workflow(
        organization_id=org.organization_id,
        name=data.name,
        description=data.description,
        status=WorkflowStatus.ACTIVE,
        trigger_type=data.trigger_type,
        schedule_interval_minutes=data.schedule_interval_minutes,
        next_run_at=now + timedelta(minutes=data.schedule_interval_minutes)
        if data.schedule_interval_minutes
        else None,
        hook_token_hash=token_hash,
        trigger_config=data.trigger_config.model_dump() if data.trigger_config else None,
        trigger_cursor=inbound_baseline(data.trigger_config, now) if data.trigger_config else None,
        steps=_dump_steps(data.steps),
        version=1,
        created_by_id=org.principal.user_id,
        updated_by_id=org.principal.user_id,
    )
    session.add(workflow)
    await session.flush()
    audit.record(
        session,
        action="workflow.created",
        ctx=ctx,
        actor_user_id=org.principal.user_id,
        organization_id=org.organization_id,
        resource_type="workflow",
        resource_id=workflow.id,
        details={
            "name": workflow.name,
            "trigger": workflow.trigger_type.value,
            "steps": len(data.steps),
        },
    )
    await session.commit()
    return (await _to_out(session, [workflow], _hook_url(settings, token) if token else None))[0]


async def update_workflow(
    session: AsyncSession,
    *,
    org: "OrgContext",
    workflow_id: uuid.UUID,
    data: WorkflowUpdate,
    settings: Settings,
    ctx: "RequestContext",
) -> WorkflowOut:
    workflow = await _get(session, workflow_id)
    changed: list[str] = []
    token: str | None = None
    now = datetime.now(UTC)

    if data.name is not None and data.name != workflow.name:
        if await _name_taken(session, data.name, exclude=workflow.id):
            raise ConflictError("A workflow with this name already exists.")
        workflow.name = data.name
        changed.append("name")
    if data.description is not None and data.description != workflow.description:
        workflow.description = data.description
        changed.append("description")
    if data.steps is not None:
        await _validate_agents(session, data.steps)
        dumped = _dump_steps(data.steps)
        if dumped != workflow.steps:
            workflow.steps = dumped
            workflow.version += 1
            changed.append("steps")

    trigger = data.trigger_type or workflow.trigger_type
    interval = data.schedule_interval_minutes or workflow.schedule_interval_minutes
    if trigger == WorkflowTrigger.SCHEDULE and interval is None:
        raise ConflictError("Scheduled workflows need an interval.")
    inbound = trigger in (WorkflowTrigger.INBOX, WorkflowTrigger.SLACK)
    config = data.trigger_config or (
        TriggerConfig.model_validate(workflow.trigger_config)
        if inbound and workflow.trigger_config and trigger == workflow.trigger_type
        else None
    )
    try:
        check_trigger(trigger, interval, config)
    except ValueError as exc:
        raise ConflictError(str(exc)) from exc
    restart_watch = inbound and (
        trigger != workflow.trigger_type
        or (config is not None and config.model_dump() != workflow.trigger_config)
        or (data.status == WorkflowStatus.ACTIVE and workflow.status != WorkflowStatus.ACTIVE)
    )
    if restart_watch and config is not None:
        # Start watching from now: nothing that arrived earlier (or while paused) triggers.
        if config.model_dump() != workflow.trigger_config:
            changed.append("trigger_config")
        workflow.trigger_config = config.model_dump()
        workflow.trigger_cursor = inbound_baseline(config, now)
        workflow.poll_error = None
        workflow.last_polled_at = None
    elif not inbound:
        workflow.trigger_config = None
        workflow.trigger_cursor = None
        workflow.poll_error = None
    reschedule = False
    if trigger != workflow.trigger_type:
        changed.append("trigger_type")
        reschedule = True
        if trigger == WorkflowTrigger.EVENT:
            token, workflow.hook_token_hash = _new_hook_token()
        else:
            workflow.hook_token_hash = None
        workflow.trigger_type = trigger
    if trigger == WorkflowTrigger.SCHEDULE:
        if interval != workflow.schedule_interval_minutes:
            changed.append("schedule_interval_minutes")
            reschedule = True
        workflow.schedule_interval_minutes = interval
    else:
        workflow.schedule_interval_minutes = None
        workflow.next_run_at = None
    if data.status is not None and data.status != workflow.status:
        workflow.status = data.status
        changed.append("status")
        reschedule = reschedule or data.status == WorkflowStatus.ACTIVE
    if reschedule and trigger == WorkflowTrigger.SCHEDULE and interval:
        workflow.next_run_at = now + timedelta(minutes=interval)

    if changed:
        workflow.updated_by_id = org.principal.user_id
        workflow.updated_at = now
        audit.record(
            session,
            action="workflow.updated",
            ctx=ctx,
            actor_user_id=org.principal.user_id,
            organization_id=org.organization_id,
            resource_type="workflow",
            resource_id=workflow.id,
            details={"changed": changed, "version": workflow.version},
        )
        await session.commit()
    return (await _to_out(session, [workflow], _hook_url(settings, token) if token else None))[0]


async def rotate_hook_token(
    session: AsyncSession,
    *,
    org: "OrgContext",
    workflow_id: uuid.UUID,
    settings: Settings,
    ctx: "RequestContext",
) -> WorkflowOut:
    workflow = await _get(session, workflow_id)
    if workflow.trigger_type != WorkflowTrigger.EVENT:
        raise ConflictError("Only event-triggered workflows have a webhook URL.")
    token, workflow.hook_token_hash = _new_hook_token()
    workflow.updated_at = datetime.now(UTC)
    audit.record(
        session,
        action="workflow.hook_rotated",
        ctx=ctx,
        actor_user_id=org.principal.user_id,
        organization_id=org.organization_id,
        resource_type="workflow",
        resource_id=workflow.id,
    )
    await session.commit()
    return (await _to_out(session, [workflow], _hook_url(settings, token)))[0]


async def delete_workflow(
    session: AsyncSession, *, org: "OrgContext", workflow_id: uuid.UUID, ctx: "RequestContext"
) -> None:
    workflow = await _get(session, workflow_id)
    running = await session.scalar(
        select(func.count())
        .select_from(WorkflowRun)
        .where(
            WorkflowRun.workflow_id == workflow.id,
            WorkflowRun.status == WorkflowRunStatus.RUNNING,
        )
    )
    if running:
        raise ConflictError("This workflow has a run in progress. Cancel it first.")
    audit.record(
        session,
        action="workflow.deleted",
        ctx=ctx,
        actor_user_id=org.principal.user_id,
        organization_id=org.organization_id,
        resource_type="workflow",
        resource_id=workflow.id,
        details={"name": workflow.name},
    )
    await session.delete(workflow)
    await session.commit()


def _check_payload(payload: dict[str, Any] | None) -> None:
    if payload is not None and len(json.dumps(payload)) > MAX_PAYLOAD_BYTES:
        raise ConflictError(f"The payload is larger than {MAX_PAYLOAD_BYTES // 1024} KB.")


def _new_run(
    workflow: Workflow,
    *,
    trigger: WorkflowTrigger,
    run_as: uuid.UUID | None,
    started_by: uuid.UUID | None,
    payload: dict[str, Any] | None,
) -> WorkflowRun:
    return WorkflowRun(
        organization_id=workflow.organization_id,
        workflow_id=workflow.id,
        workflow_name=workflow.name,
        workflow_version=workflow.version,
        trigger=trigger,
        status=WorkflowRunStatus.RUNNING,
        steps=workflow.steps,
        current_step=-1,
        step_results=[],
        trigger_payload=payload,
        run_as_user_id=run_as,
        started_by_id=started_by,
    )


async def start_run(
    session: AsyncSession,
    *,
    org: "OrgContext",
    workflow_id: uuid.UUID,
    payload: dict[str, Any] | None,
    ctx: "RequestContext",
) -> WorkflowRunOut:
    """Run now, as the person asking. Works while paused (pausing only stops triggers)."""
    workflow = await _get(session, workflow_id)
    _check_payload(payload)
    await _validate_agents(session, [WorkflowStep.model_validate(s) for s in workflow.steps])
    run = _new_run(
        workflow,
        trigger=WorkflowTrigger.MANUAL,
        run_as=org.principal.user_id,
        started_by=org.principal.user_id,
        payload=payload,
    )
    session.add(run)
    await session.flush()
    audit.record(
        session,
        action="workflow.run_started",
        ctx=ctx,
        actor_user_id=org.principal.user_id,
        organization_id=org.organization_id,
        resource_type="workflow_run",
        resource_id=run.id,
        details={"workflow": workflow.name, "trigger": "manual", "version": workflow.version},
    )
    await session.commit()
    return (await _runs_out(session, [run]))[0]


async def trigger_from_hook(
    session: AsyncSession, *, token: str, payload: dict[str, Any], ctx: "RequestContext"
) -> tuple[uuid.UUID, uuid.UUID]:
    """System session. Starts an event run as the workflow's creator. Returns (workflow, run)."""
    workflow = await session.scalar(
        select(Workflow).where(Workflow.hook_token_hash == hash_token(token))
    )
    if workflow is None or workflow.trigger_type != WorkflowTrigger.EVENT:
        raise NotFoundError("Unknown webhook.")
    if workflow.status != WorkflowStatus.ACTIVE:
        raise ConflictError("This workflow is paused.")
    _check_payload(payload)
    owner_role = (
        await session.scalar(
            select(Membership.role).where(
                Membership.user_id == workflow.created_by_id,
                Membership.organization_id == workflow.organization_id,
            )
        )
        if workflow.created_by_id
        else None
    )
    if owner_role is None or not owner_role.at_least(MembershipRole.MEMBER):
        raise ConflictError(
            "The person who created this workflow can no longer run tasks in the organization."
        )
    running = await session.scalar(
        select(func.count())
        .select_from(WorkflowRun)
        .where(
            WorkflowRun.workflow_id == workflow.id,
            WorkflowRun.status == WorkflowRunStatus.RUNNING,
        )
    )
    if (running or 0) >= MAX_CONCURRENT_EVENT_RUNS:
        raise ConflictError("Too many runs of this workflow are in progress. Try again later.")
    run = _new_run(
        workflow,
        trigger=WorkflowTrigger.EVENT,
        run_as=workflow.created_by_id,
        started_by=None,
        payload=payload,
    )
    session.add(run)
    await session.flush()
    audit.record(
        session,
        action="workflow.run_started",
        ctx=ctx,
        actor_user_id=None,
        organization_id=workflow.organization_id,
        resource_type="workflow_run",
        resource_id=run.id,
        details={"workflow": workflow.name, "trigger": "event", "version": workflow.version},
    )
    await session.commit()
    return workflow.id, run.id


async def _runs_out(session: AsyncSession, runs: list[WorkflowRun]) -> list[WorkflowRunOut]:
    people = await _people(session, {r.run_as_user_id for r in runs})
    return [
        WorkflowRunOut(
            id=r.id,
            workflow_id=r.workflow_id,
            workflow_name=r.workflow_name,
            workflow_version=r.workflow_version,
            trigger=r.trigger,
            status=r.status,
            current_step=r.current_step,
            step_count=len(r.steps),
            run_as=_person(people, r.run_as_user_id),
            result=r.result,
            error_code=r.error_code,
            error_message=r.error_message,
            cancel_requested=r.cancel_requested_at is not None,
            created_at=r.created_at,
            finished_at=r.finished_at,
        )
        for r in runs
    ]


async def _get_run(session: AsyncSession, run_id: uuid.UUID) -> WorkflowRun:
    run = await session.scalar(select(WorkflowRun).where(WorkflowRun.id == run_id))
    if run is None:
        raise NotFoundError("Workflow run not found.")
    return run


async def list_runs(
    session: AsyncSession, *, workflow_id: uuid.UUID | None, limit: int
) -> list[WorkflowRunOut]:
    query = select(WorkflowRun).order_by(WorkflowRun.created_at.desc()).limit(limit)
    if workflow_id is not None:
        query = query.where(WorkflowRun.workflow_id == workflow_id)
    return await _runs_out(session, list((await session.scalars(query)).all()))


async def get_run(session: AsyncSession, run_id: uuid.UUID) -> WorkflowRunDetail:
    run = await _get_run(session, run_id)
    tasks = {
        t.workflow_step: t
        for t in (await session.scalars(select(Task).where(Task.workflow_run_id == run.id))).all()
    }
    reached = {int(r["index"]): r for r in run.step_results}
    steps: list[WorkflowRunStep] = []
    for index, raw in enumerate(run.steps):
        step = WorkflowStep.model_validate(raw)
        entry = reached.get(index)
        task = tasks.get(index)
        if entry is not None and entry.get("skipped"):
            state: Any = "skipped"
        elif task is not None:
            state = task.status
        elif run.status == WorkflowRunStatus.RUNNING:
            state = "pending"
        else:
            # The run ended before reaching this step.
            state = "skipped"
        steps.append(
            WorkflowRunStep(
                index=index,
                name=step.name,
                agent_id=step.agent_id,
                condition=step.condition.describe(),
                state=state,
                reason=(entry or {}).get("reason")
                or (
                    "The run ended before this step."
                    if state == "skipped" and entry is None
                    else None
                ),
                task_id=task.id if task else None,
                result=task.result if task else None,
                error_message=task.error_message if task else None,
            )
        )
    base = (await _runs_out(session, [run]))[0]
    return WorkflowRunDetail(**base.model_dump(), trigger_payload=run.trigger_payload, steps=steps)


async def cancel_run(
    session: AsyncSession, *, org: "OrgContext", run_id: uuid.UUID, ctx: "RequestContext"
) -> WorkflowRunOut:
    run = await _get_run(session, run_id)
    if run.run_as_user_id != org.principal.user_id and not org.role.at_least(MembershipRole.ADMIN):
        raise ForbiddenError("Only the person this run acts as, or an admin, can cancel it.")
    if run.status != WorkflowRunStatus.RUNNING:
        raise ConflictError(f"This run already {run.status.value}.")
    now = datetime.now(UTC)
    run.cancel_requested_at = now
    run.status = WorkflowRunStatus.CANCELLED
    run.finished_at = now
    run.error_code = "cancelled"
    run.error_message = "Cancelled by a person."
    current = await session.scalar(
        select(Task).where(Task.workflow_run_id == run.id, Task.workflow_step == run.current_step)
    )
    if current is not None and not current.status.terminal:
        current.cancel_requested_at = now
        if current.status == TaskStatus.QUEUED:
            current.status = TaskStatus.CANCELLED
            current.finished_at = now
    audit.record(
        session,
        action="workflow.run_cancelled",
        ctx=ctx,
        actor_user_id=org.principal.user_id,
        organization_id=org.organization_id,
        resource_type="workflow_run",
        resource_id=run.id,
        details={"workflow": run.workflow_name, "step": run.current_step + 1},
    )
    await session.commit()
    return (await _runs_out(session, [run]))[0]
