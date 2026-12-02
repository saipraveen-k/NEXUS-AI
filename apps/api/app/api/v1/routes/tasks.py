"""Tasks (natural-language requests to NEXUS AI) and their execution history.

Organization: X-Organization-ID. Any member can read; members and above can
submit, cancel (their own; admins: any) and retry. Viewers are read-only.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from redis.exceptions import RedisError

from app.ai.anthropic_provider import NOT_CONFIGURED_MESSAGE
from app.ai.provider import ModelProvider, ProviderNotConfiguredError
from app.api.deps import (
    OrgContext,
    OrgContextDep,
    OrgDbDep,
    RequestContextDep,
    SettingsDep,
    get_rate_limiter,
    require_role,
)
from app.api.v1.routes.agents import get_model_provider
from app.core.errors import RateLimitedError, ServiceUnavailableError
from app.core.rate_limit import RateLimiter
from app.models.organization import MembershipRole
from app.models.task import TaskStatus
from app.schemas.errors import error_responses
from app.schemas.tasks import (
    ConversationOut,
    RunDetail,
    RunEventOut,
    RunOut,
    TaskCreate,
    TaskDetail,
    TaskOut,
    TaskPage,
    TaskStats,
)
from app.services import tasks as task_service

router = APIRouter(tags=["tasks"])

MemberDep = Annotated[OrgContext, Depends(require_role(MembershipRole.MEMBER))]
ProviderDep = Annotated[ModelProvider, Depends(get_model_provider)]
LimiterDep = Annotated[RateLimiter, Depends(get_rate_limiter)]


async def _enforce_task_rate(limiter: RateLimiter, org: OrgContext, per_hour: int) -> None:
    try:
        result = await limiter.hit(
            f"tasks:org:{org.organization_id}", limit=per_hour, window_seconds=3600
        )
    except RedisError as exc:
        raise ServiceUnavailableError("Task submission is temporarily unavailable.") from exc
    if not result.allowed:
        raise RateLimitedError(
            "This organization reached its hourly task limit.",
            retry_after_seconds=result.retry_after_seconds,
        )


@router.post(
    "/tasks",
    response_model=TaskOut,
    status_code=status.HTTP_202_ACCEPTED,
    responses=error_responses(401, 403, 404, 409, 429, 503),
    summary="Submit a task (queued for the agent runtime)",
    description=(
        "Defaults to the organization's active Supervisor agent. `follow_up_of` continues an "
        "earlier task's conversation with its context."
    ),
)
async def create_task(
    body: TaskCreate,
    org: MemberDep,
    session: OrgDbDep,
    provider: ProviderDep,
    limiter: LimiterDep,
    settings: SettingsDep,
    ctx: RequestContextDep,
) -> TaskOut:
    if not provider.configured:
        raise ProviderNotConfiguredError(NOT_CONFIGURED_MESSAGE)
    await _enforce_task_rate(limiter, org, settings.tasks_per_hour)
    return await task_service.create_task(session, org=org, data=body, ctx=ctx)


@router.get("/tasks", response_model=TaskPage, responses=error_responses(400, 401, 404))
async def list_tasks(
    _org: OrgContextDep,
    session: OrgDbDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    cursor: Annotated[str | None, Query(max_length=200)] = None,
    status_filter: Annotated[TaskStatus | None, Query(alias="status")] = None,
    conversation_id: uuid.UUID | None = None,
) -> TaskPage:
    return await task_service.list_tasks(
        session, limit=limit, cursor=cursor, status=status_filter, conversation_id=conversation_id
    )


@router.get(
    "/tasks/stats",
    response_model=TaskStats,
    responses=error_responses(401, 404),
    summary="Task counts by status for the organization",
)
async def read_task_stats(_org: OrgContextDep, session: OrgDbDep) -> TaskStats:
    return await task_service.task_stats(session)


@router.get(
    "/tasks/conversations",
    response_model=list[ConversationOut],
    responses=error_responses(401, 404),
    summary="Recent conversations (a task and its follow-ups)",
)
async def list_conversations(
    _org: OrgContextDep,
    session: OrgDbDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
) -> list[ConversationOut]:
    return await task_service.list_conversations(session, limit=limit)


@router.get("/tasks/{task_id}", response_model=TaskDetail, responses=error_responses(401, 404))
async def read_task(
    task_id: uuid.UUID, _org: OrgContextDep, session: OrgDbDep, response: Response
) -> TaskDetail:
    response.headers["Cache-Control"] = "no-store"
    return await task_service.get_task(session, task_id)


@router.get(
    "/tasks/{task_id}/timeline",
    response_model=list[RunEventOut],
    responses=error_responses(401, 404),
    summary="Execution events in order; poll with after_seq for new ones",
)
async def read_timeline(
    task_id: uuid.UUID,
    _org: OrgContextDep,
    session: OrgDbDep,
    after_seq: Annotated[int, Query(ge=0)] = 0,
) -> list[RunEventOut]:
    return await task_service.timeline(session, task_id, after_seq=after_seq)


@router.post(
    "/tasks/{task_id}/cancel",
    response_model=TaskOut,
    responses=error_responses(401, 403, 404, 409),
    summary="Cancel a queued task, or stop a running one before its next step",
)
async def cancel_task(
    task_id: uuid.UUID, org: MemberDep, session: OrgDbDep, ctx: RequestContextDep
) -> TaskOut:
    return await task_service.cancel_task(session, task_id=task_id, org=org, ctx=ctx)


@router.post(
    "/tasks/{task_id}/retry",
    response_model=TaskOut,
    status_code=status.HTTP_202_ACCEPTED,
    responses=error_responses(401, 403, 404, 409, 429, 503),
    summary="Re-run a failed or cancelled task as a new task",
)
async def retry_task(
    task_id: uuid.UUID,
    org: MemberDep,
    session: OrgDbDep,
    provider: ProviderDep,
    limiter: LimiterDep,
    settings: SettingsDep,
    ctx: RequestContextDep,
) -> TaskOut:
    if not provider.configured:
        raise ProviderNotConfiguredError(NOT_CONFIGURED_MESSAGE)
    await _enforce_task_rate(limiter, org, settings.tasks_per_hour)
    return await task_service.retry_task(session, task_id=task_id, org=org, ctx=ctx)


@router.get("/runs", response_model=list[RunOut], responses=error_responses(401, 404))
async def list_runs(
    _org: OrgContextDep,
    session: OrgDbDep,
    task_id: uuid.UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[RunOut]:
    return await task_service.list_runs(session, task_id=task_id, limit=limit)


@router.get("/runs/{run_id}", response_model=RunDetail, responses=error_responses(401, 404))
async def read_run(run_id: uuid.UUID, _org: OrgContextDep, session: OrgDbDep) -> RunDetail:
    return await task_service.get_run(session, run_id)


@router.get(
    "/runs/{run_id}/events", response_model=list[RunEventOut], responses=error_responses(401, 404)
)
async def read_run_events(
    run_id: uuid.UUID, _org: OrgContextDep, session: OrgDbDep
) -> list[RunEventOut]:
    return await task_service.run_events(session, run_id)
