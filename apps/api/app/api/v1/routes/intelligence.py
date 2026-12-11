"""NAIE: model routing policy, registry, history and metrics.

Any member can read. Only admins can change the policy or preview a decision.
"""

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from redis.asyncio import Redis
from sqlalchemy import select

from app.ai.provider import ModelProvider
from app.api.deps import (
    OrgContext,
    OrgContextDep,
    OrgDbDep,
    RequestContextDep,
    SettingsDep,
    get_redis,
    require_role,
)
from app.api.v1.routes.agents import get_model_provider
from app.intelligence.failover import RedisCircuitBreaker
from app.intelligence.types import Trigger
from app.models.organization import MembershipRole, Organization
from app.schemas.errors import error_responses
from app.schemas.intelligence import (
    DecisionDetailOut,
    DecisionPage,
    IntelligenceStatusOut,
    MetricsOut,
    PolicyCreate,
    PolicyOut,
    PolicyUpdate,
    PreviewIn,
    PreviewOut,
    RegistryModelOut,
)
from app.services import intelligence as service

router = APIRouter(prefix="/ai/intelligence", tags=["ai intelligence"])

AdminDep = Annotated[OrgContext, Depends(require_role(MembershipRole.ADMIN))]
ProviderDep = Annotated[ModelProvider, Depends(get_model_provider)]
RedisDep = Annotated[Redis, Depends(get_redis)]


@router.get(
    "/status",
    response_model=IntelligenceStatusOut,
    responses=error_responses(400, 401, 404),
    summary="Active policy, provider health and this month's AI budget",
)
async def read_status(
    org: OrgContextDep,
    session: OrgDbDep,
    provider: ProviderDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> IntelligenceStatusOut:
    return await service.status(
        session,
        organization_id=org.organization_id,
        provider=provider,
        breaker=RedisCircuitBreaker(redis),
        enabled=settings.naie_enabled,
        gemini_tier=settings.gemini_billing_tier,
    )


@router.get(
    "/models",
    response_model=list[RegistryModelOut],
    responses=error_responses(400, 401, 404),
    summary="Model registry: capabilities, prices and whether each model can be used now",
)
async def read_models(
    org: OrgContextDep,
    session: OrgDbDep,
    provider: ProviderDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> list[RegistryModelOut]:
    return await service.list_models(
        session,
        organization_id=org.organization_id,
        provider=provider,
        breaker=RedisCircuitBreaker(redis),
        gemini_tier=settings.gemini_billing_tier,
    )


@router.get(
    "/policies",
    response_model=list[PolicyOut],
    responses=error_responses(400, 401, 404),
    summary="Routing policies; the active one comes first",
)
async def read_policies(org: OrgContextDep, session: OrgDbDep) -> list[PolicyOut]:
    return await service.list_policies(session, org.organization_id)


@router.post(
    "/policies",
    response_model=PolicyOut,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(400, 401, 403, 404, 409, 422),
    summary="Create a routing policy (admins). Making it active replaces the current one.",
)
async def create_policy(
    body: PolicyCreate, org: AdminDep, session: OrgDbDep, ctx: RequestContextDep
) -> PolicyOut:
    return await service.create_policy(session, org=org, data=body, ctx=ctx)


@router.patch(
    "/policies/{policy_id}",
    response_model=PolicyOut,
    responses=error_responses(400, 401, 403, 404, 409, 422),
    summary="Change a routing policy (admins). Fails if it changed since it was read.",
)
async def update_policy(
    policy_id: uuid.UUID,
    body: PolicyUpdate,
    org: AdminDep,
    session: OrgDbDep,
    ctx: RequestContextDep,
) -> PolicyOut:
    return await service.update_policy(session, org=org, policy_id=policy_id, data=body, ctx=ctx)


@router.get(
    "/decisions",
    response_model=DecisionPage,
    responses=error_responses(400, 401, 404, 422),
    summary="Routing history, newest first",
)
async def read_decisions(
    org: OrgContextDep,
    session: OrgDbDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    before: datetime | None = None,
    model_id: Annotated[str | None, Query(max_length=80)] = None,
    trigger: Trigger | None = None,
    task_id: uuid.UUID | None = None,
) -> DecisionPage:
    return await service.list_decisions(
        session,
        org.organization_id,
        limit=limit,
        before=before,
        model_id=model_id,
        trigger=trigger,
        task_id=task_id,
    )


@router.get(
    "/decisions/{decision_id}",
    response_model=DecisionDetailOut,
    responses=error_responses(400, 401, 404),
    summary="One decision: how the task was read, every candidate's score, and what happened",
)
async def read_decision(
    decision_id: uuid.UUID, org: OrgContextDep, session: OrgDbDep
) -> DecisionDetailOut:
    return await service.get_decision(session, org.organization_id, decision_id)


@router.get(
    "/metrics",
    response_model=MetricsOut,
    responses=error_responses(400, 401, 404, 422),
    summary="Measured results per model",
)
async def read_metrics(
    org: OrgContextDep,
    session: OrgDbDep,
    days: Annotated[int, Query(ge=1, le=90)] = 30,
) -> MetricsOut:
    return await service.metrics(session, org.organization_id, days=days)


@router.post(
    "/preview",
    response_model=PreviewOut,
    responses=error_responses(400, 401, 403, 404, 422),
    summary="What routing would choose for a task (admins). Calls no model and saves nothing.",
)
async def preview(
    body: PreviewIn,
    org: AdminDep,
    session: OrgDbDep,
    provider: ProviderDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> PreviewOut:
    name = await session.scalar(
        select(Organization.name).where(Organization.id == org.organization_id)
    )
    return await service.preview(
        session,
        organization_id=org.organization_id,
        organization_name=name or "",
        data=body,
        provider=provider,
        breaker=RedisCircuitBreaker(redis),
        gemini_tier=settings.gemini_billing_tier,
    )
