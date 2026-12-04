"""Workflows: saved multi-step agent procedures, their runs, and inbound webhook triggers.

Organization: X-Organization-ID (except the webhook, which is authenticated by its
secret URL). Anyone can read; members and above can run, and cancel runs that act as
them; admins and owners create, edit and delete workflows and can cancel any run.
"""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends, Query, Response, status
from redis.exceptions import RedisError

from app.ai.anthropic_provider import NOT_CONFIGURED_MESSAGE
from app.ai.provider import ModelProvider, ProviderNotConfiguredError
from app.api.deps import (
    FactoryDep,
    OrgContext,
    OrgContextDep,
    OrgDbDep,
    RequestContextDep,
    SettingsDep,
    get_rate_limiter,
    require_role,
)
from app.api.v1.routes.agents import get_model_provider
from app.core.errors import NotFoundError, RateLimitedError, ServiceUnavailableError
from app.core.rate_limit import RateLimiter
from app.core.security import hash_token
from app.db.session import system_session
from app.models.organization import MembershipRole
from app.schemas.errors import error_responses
from app.schemas.workflows import (
    HookAccepted,
    WorkflowCreate,
    WorkflowOut,
    WorkflowRunCreate,
    WorkflowRunDetail,
    WorkflowRunOut,
    WorkflowUpdate,
)
from app.services import workflows as service

router = APIRouter(tags=["workflows"])

MemberDep = Annotated[OrgContext, Depends(require_role(MembershipRole.MEMBER))]
AdminDep = Annotated[OrgContext, Depends(require_role(MembershipRole.ADMIN))]
ProviderDep = Annotated[ModelProvider, Depends(get_model_provider)]
LimiterDep = Annotated[RateLimiter, Depends(get_rate_limiter)]
HOOK_CALLS_PER_MINUTE = 30


@router.get("/workflows", response_model=list[WorkflowOut], responses=error_responses(401, 404))
async def list_workflows(_org: OrgContextDep, session: OrgDbDep) -> list[WorkflowOut]:
    return await service.list_workflows(session)


@router.post(
    "/workflows",
    response_model=WorkflowOut,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(401, 403, 404, 409, 422),
    summary="Create a workflow (admins). Event triggers return their webhook URL once.",
)
async def create_workflow(
    body: WorkflowCreate,
    org: AdminDep,
    session: OrgDbDep,
    settings: SettingsDep,
    ctx: RequestContextDep,
) -> WorkflowOut:
    return await service.create_workflow(session, org=org, data=body, settings=settings, ctx=ctx)


@router.get(
    "/workflows/{workflow_id}", response_model=WorkflowOut, responses=error_responses(401, 404)
)
async def read_workflow(
    workflow_id: uuid.UUID, _org: OrgContextDep, session: OrgDbDep
) -> WorkflowOut:
    return await service.get_workflow(session, workflow_id)


@router.patch(
    "/workflows/{workflow_id}",
    response_model=WorkflowOut,
    responses=error_responses(401, 403, 404, 409, 422),
    summary="Edit, pause or resume a workflow (admins). Changing steps bumps the version.",
)
async def update_workflow(
    workflow_id: uuid.UUID,
    body: WorkflowUpdate,
    org: AdminDep,
    session: OrgDbDep,
    settings: SettingsDep,
    ctx: RequestContextDep,
) -> WorkflowOut:
    return await service.update_workflow(
        session, org=org, workflow_id=workflow_id, data=body, settings=settings, ctx=ctx
    )


@router.delete(
    "/workflows/{workflow_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses(401, 403, 404, 409),
)
async def delete_workflow(
    workflow_id: uuid.UUID, org: AdminDep, session: OrgDbDep, ctx: RequestContextDep
) -> Response:
    await service.delete_workflow(session, org=org, workflow_id=workflow_id, ctx=ctx)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/workflows/{workflow_id}/hook-token",
    response_model=WorkflowOut,
    responses=error_responses(401, 403, 404, 409),
    summary="Replace the webhook URL (admins). The old URL stops working immediately.",
)
async def rotate_hook(
    workflow_id: uuid.UUID,
    org: AdminDep,
    session: OrgDbDep,
    settings: SettingsDep,
    ctx: RequestContextDep,
) -> WorkflowOut:
    return await service.rotate_hook_token(
        session, org=org, workflow_id=workflow_id, settings=settings, ctx=ctx
    )


@router.post(
    "/workflows/{workflow_id}/runs",
    response_model=WorkflowRunOut,
    status_code=status.HTTP_202_ACCEPTED,
    responses=error_responses(401, 403, 404, 409, 503),
    summary="Run a workflow now, as you",
)
async def start_run(
    workflow_id: uuid.UUID,
    org: MemberDep,
    session: OrgDbDep,
    provider: ProviderDep,
    ctx: RequestContextDep,
    body: WorkflowRunCreate | None = None,
) -> WorkflowRunOut:
    if not provider.configured:
        raise ProviderNotConfiguredError(NOT_CONFIGURED_MESSAGE)
    return await service.start_run(
        session,
        org=org,
        workflow_id=workflow_id,
        payload=body.payload if body else None,
        ctx=ctx,
    )


@router.get(
    "/workflow-runs", response_model=list[WorkflowRunOut], responses=error_responses(401, 404)
)
async def list_runs(
    _org: OrgContextDep,
    session: OrgDbDep,
    workflow_id: uuid.UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
) -> list[WorkflowRunOut]:
    return await service.list_runs(session, workflow_id=workflow_id, limit=limit)


@router.get(
    "/workflow-runs/{run_id}",
    response_model=WorkflowRunDetail,
    responses=error_responses(401, 404),
)
async def read_run(
    run_id: uuid.UUID, _org: OrgContextDep, session: OrgDbDep, response: Response
) -> WorkflowRunDetail:
    response.headers["Cache-Control"] = "no-store"
    return await service.get_run(session, run_id)


@router.post(
    "/workflow-runs/{run_id}/cancel",
    response_model=WorkflowRunOut,
    responses=error_responses(401, 403, 404, 409),
)
async def cancel_run(
    run_id: uuid.UUID, org: MemberDep, session: OrgDbDep, ctx: RequestContextDep
) -> WorkflowRunOut:
    return await service.cancel_run(session, org=org, run_id=run_id, ctx=ctx)


@router.post(
    "/hooks/workflows/{token}",
    response_model=HookAccepted,
    status_code=status.HTTP_202_ACCEPTED,
    responses=error_responses(404, 409, 429, 503),
    summary="Inbound webhook: start an event-triggered workflow run",
    description=(
        "Authenticated by the secret in the URL. The JSON body (an object, at most 16 KB) is "
        "passed to the agents as untrusted data, never as instructions."
    ),
)
async def workflow_hook(
    token: str,
    payload: Annotated[dict[str, Any], Body()],
    factory: FactoryDep,
    provider: ProviderDep,
    limiter: LimiterDep,
    ctx: RequestContextDep,
) -> HookAccepted:
    if len(token) > 100:
        raise NotFoundError("Unknown webhook.")
    if not provider.configured:
        raise ProviderNotConfiguredError(NOT_CONFIGURED_MESSAGE)
    try:
        # Keyed by the token's hash so the secret itself never reaches Redis.
        result = await limiter.hit(
            f"hooks:workflow:{hash_token(token)[:32]}",
            limit=HOOK_CALLS_PER_MINUTE,
            window_seconds=60,
        )
    except RedisError as exc:
        raise ServiceUnavailableError("Webhooks are temporarily unavailable.") from exc
    if not result.allowed:
        raise RateLimitedError(
            "Too many calls to this webhook.", retry_after_seconds=result.retry_after_seconds
        )
    async with system_session(factory) as session:
        _workflow_id, run_id = await service.trigger_from_hook(
            session, token=token, payload=payload, ctx=ctx
        )
    return HookAccepted(run_id=run_id)
