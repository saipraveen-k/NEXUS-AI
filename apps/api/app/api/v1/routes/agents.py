"""Agent registry endpoints. Organization is selected with X-Organization-ID.

Read access: any member. Configuration changes and test runs: admins and owners
(test runs spend the organization's model budget).
"""

import asyncio
import time
import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request, status
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.agents import service as agent_service
from app.ai.catalog import estimate_cost_usd, get_model
from app.ai.prompts import build_system_prompt
from app.ai.provider import (
    NO_PROVIDER_MESSAGE,
    GenerationRequest,
    GenerationResult,
    ModelProvider,
    ProviderError,
    ProviderNotConfiguredError,
    user_text,
)
from app.api.deps import (
    FactoryDep,
    OrgContext,
    OrgContextDep,
    OrgDbDep,
    RequestContextDep,
    SettingsDep,
    get_rate_limiter,
    get_redis,
    require_role,
)
from app.core.config import Settings
from app.core.errors import RateLimitedError, ServiceUnavailableError
from app.core.rate_limit import RateLimiter
from app.db.session import tenant_session
from app.intelligence.controller import AgentRouter, RoutedAgent, TaskRouter
from app.intelligence.failover import RedisCircuitBreaker
from app.intelligence.store import RoutingStore
from app.models.organization import MembershipRole
from app.schemas.agents import (
    AgentCreate,
    AgentDetail,
    AgentFromTemplate,
    AgentLimits,
    AgentSummary,
    AgentTestRequest,
    AgentTestResult,
    AgentUpdate,
    AgentVersionCreate,
    AgentVersionOut,
    UsageOut,
)
from app.schemas.errors import error_responses
from app.schemas.industry import IndustryPackOut, PackApplied
from app.services import industry, plans

router = APIRouter(prefix="/agents", tags=["agents"])

AdminDep = Annotated[OrgContext, Depends(require_role(MembershipRole.ADMIN))]


def get_model_provider(request: Request) -> ModelProvider:
    provider: ModelProvider = request.app.state.model_provider
    return provider


ProviderDep = Annotated[ModelProvider, Depends(get_model_provider)]
LimiterDep = Annotated[RateLimiter, Depends(get_rate_limiter)]
RedisDep = Annotated[Redis, Depends(get_redis)]


@router.get("", response_model=list[AgentSummary], responses=error_responses(401, 404))
async def list_agents(_ctx: OrgContextDep, session: OrgDbDep) -> list[AgentSummary]:
    return await agent_service.list_agents(session)


@router.post(
    "",
    response_model=AgentDetail,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(401, 403, 404, 409),
    summary="Create a custom agent (version 1)",
)
async def create_agent(
    body: AgentCreate, ctx: AdminDep, session: OrgDbDep, request_ctx: RequestContextDep
) -> AgentDetail:
    return await agent_service.create_agent(
        session,
        organization_id=ctx.organization_id,
        user_id=ctx.principal.user_id,
        data=body,
        ctx=request_ctx,
    )


@router.post(
    "/from-template",
    response_model=AgentDetail,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(401, 403, 404, 409),
    summary="Add one of the built-in agents to this organization",
)
async def create_from_template(
    body: AgentFromTemplate,
    ctx: AdminDep,
    session: OrgDbDep,
    request_ctx: RequestContextDep,
    settings: SettingsDep,
) -> AgentDetail:
    return await agent_service.create_from_template(
        session,
        organization_id=ctx.organization_id,
        user_id=ctx.principal.user_id,
        agent_type=body.agent_type,
        name=body.name,
        ctx=request_ctx,
        settings=settings,
    )


@router.get(
    "/industry-packs",
    response_model=list[IndustryPackOut],
    responses=error_responses(401, 404),
    summary="Starter sets of agents and workflows for common types of business",
)
async def list_industry_packs(_ctx: OrgContextDep) -> list[IndustryPackOut]:
    return industry.list_packs()


@router.post(
    "/industry-packs/{key}/apply",
    response_model=PackApplied,
    responses=error_responses(401, 403, 404, 409),
    summary="Add a pack's agents and manual workflows to this organization (admins)",
    description=(
        "Agents that already exist by name are reused; workflows whose name is taken are "
        "skipped. Workflows start with a manual trigger, so nothing runs until someone starts "
        "it or an admin changes the trigger. Plan limits are checked for the whole pack first."
    ),
)
async def apply_industry_pack(
    key: str,
    ctx: AdminDep,
    session: OrgDbDep,
    settings: SettingsDep,
    request_ctx: RequestContextDep,
) -> PackApplied:
    return await industry.apply_pack(session, org=ctx, key=key, settings=settings, ctx=request_ctx)


@router.get("/{agent_id}", response_model=AgentDetail, responses=error_responses(401, 404))
async def read_agent(agent_id: uuid.UUID, _ctx: OrgContextDep, session: OrgDbDep) -> AgentDetail:
    return await agent_service.get_agent(session, agent_id)


@router.patch(
    "/{agent_id}",
    response_model=AgentDetail,
    responses=error_responses(401, 403, 404, 409),
    summary="Rename, re-describe, enable or disable an agent",
)
async def update_agent(
    agent_id: uuid.UUID,
    body: AgentUpdate,
    ctx: AdminDep,
    session: OrgDbDep,
    request_ctx: RequestContextDep,
) -> AgentDetail:
    return await agent_service.update_agent(
        session, agent_id=agent_id, user_id=ctx.principal.user_id, data=body, ctx=request_ctx
    )


@router.get(
    "/{agent_id}/versions",
    response_model=list[AgentVersionOut],
    responses=error_responses(401, 404),
)
async def list_versions(
    agent_id: uuid.UUID, _ctx: OrgContextDep, session: OrgDbDep
) -> list[AgentVersionOut]:
    return await agent_service.list_versions(session, agent_id)


@router.post(
    "/{agent_id}/versions",
    response_model=AgentDetail,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(401, 403, 404, 422),
    summary="Save a new configuration version (previous versions stay immutable)",
)
async def create_version(
    agent_id: uuid.UUID,
    body: AgentVersionCreate,
    ctx: AdminDep,
    session: OrgDbDep,
    request_ctx: RequestContextDep,
) -> AgentDetail:
    return await agent_service.create_version(
        session,
        agent_id=agent_id,
        user_id=ctx.principal.user_id,
        config=body.config,
        change_note=body.change_note,
        ctx=request_ctx,
    )


async def _route_test_run(
    runnable: agent_service.RunnableAgent,
    text: str,
    system: str,
    limits: AgentLimits,
    ctx: OrgContext,
    factory: async_sessionmaker[AsyncSession],
    provider: ModelProvider,
    redis: Redis,
    settings: Settings,
) -> AgentRouter:
    """A test run follows the organization's routing policy and budget, like a real run."""
    agent, version = runnable.agent, runnable.version

    async def no_timeline(type_: str, message: str, data: dict[str, Any]) -> None:
        return None

    task_router = await TaskRouter.create(
        provider=provider,
        store=RoutingStore(
            lambda: tenant_session(
                factory, user_id=ctx.principal.user_id, organization_id=ctx.organization_id
            ),
            organization_id=ctx.organization_id,
            task_id=None,
        ),
        breaker=RedisCircuitBreaker(redis),
        gemini_tier=settings.gemini_billing_tier,
    )
    return await task_router.start(
        RoutedAgent(
            name=agent.name,
            agent_type=agent.agent_type.value,
            model_id=version.model_id,
            effort=version.effort,
            temperature=version.temperature,
            tools=(),  # test runs never use tools
            max_output_tokens=limits.max_output_tokens,
            max_steps=1,
            adaptive=version.routing_mode == "adaptive",
        ),
        text=text,
        system=system,
        messages=[user_text(text)],
        tools=[],
        run_id=None,
        emit=no_timeline,
    )


@router.post(
    "/{agent_id}/test",
    response_model=AgentTestResult,
    responses=error_responses(401, 403, 404, 429, 502, 503, 504),
    summary="Run the agent's current version once against its real model (no tools)",
    description=(
        "Sends one message with the agent's instructions and model settings. Tools are not "
        "executed in test runs. Token usage is recorded and the run is audited."
    ),
)
async def test_agent(
    agent_id: uuid.UUID,
    body: AgentTestRequest,
    ctx: AdminDep,
    factory: FactoryDep,
    provider: ProviderDep,
    limiter: LimiterDep,
    redis: RedisDep,
    settings: SettingsDep,
    request_ctx: RequestContextDep,
) -> AgentTestResult:
    async with tenant_session(
        factory, user_id=ctx.principal.user_id, organization_id=ctx.organization_id
    ) as session:
        runnable = await agent_service.load_runnable(session, agent_id)
        await plans.require_tokens(session, ctx.organization_id)

    if not provider.configured:
        raise ProviderNotConfiguredError(NO_PROVIDER_MESSAGE)

    try:
        limit = await limiter.hit(
            f"agent-test:org:{ctx.organization_id}",
            limit=settings.agent_test_runs_per_hour,
            window_seconds=3600,
        )
    except RedisError as exc:
        raise ServiceUnavailableError("Test runs are temporarily unavailable.") from exc
    if not limit.allowed:
        raise RateLimitedError(
            "This organization reached its hourly test-run limit.",
            retry_after_seconds=limit.retry_after_seconds,
        )

    version = runnable.version
    limits = AgentLimits.model_validate(version.limits)
    system = build_system_prompt(
        organization_name=runnable.organization_name,
        agent_name=runnable.agent.name,
        instructions=version.instructions,
    )
    request = GenerationRequest(
        model_id=version.model_id,
        system=system,
        messages=[user_text(body.input)],
        max_output_tokens=limits.max_output_tokens,
        effort=version.effort,  # type: ignore[arg-type]  # validated on write
        temperature=version.temperature,
    )

    async def run() -> GenerationResult:
        if not settings.naie_enabled:
            return await provider.generate(request)
        router = await _route_test_run(
            runnable, body.input, system, limits, ctx, factory, provider, redis, settings
        )
        return await router.generate(system=system, messages=request.messages, tools=[])

    started = time.perf_counter()
    try:
        result = await asyncio.wait_for(run(), timeout=limits.timeout_seconds)
    except TimeoutError as exc:
        raise ProviderError(
            f"The agent did not finish within its {limits.timeout_seconds}s limit.",
            code="agent_timeout",
        ) from exc
    latency_ms = round((time.perf_counter() - started) * 1000)

    async with tenant_session(
        factory, user_id=ctx.principal.user_id, organization_id=ctx.organization_id
    ) as session:
        await agent_service.record_test_run(
            session,
            runnable=runnable,
            user_id=ctx.principal.user_id,
            result=result,
            latency_ms=latency_ms,
            input_chars=len(body.input),
            ctx=request_ctx,
        )

    model = get_model(result.model_id) or get_model(version.model_id)
    cost = (
        estimate_cost_usd(
            model,
            input_tokens=result.usage.input_tokens,
            output_tokens=result.usage.output_tokens,
        )
        if model
        else 0.0
    )
    return AgentTestResult(
        output=result.text,
        stop_reason=result.stop_reason,
        agent_version=version.version,
        requested_model_id=version.model_id,
        model_id=result.model_id,
        fallback_used=result.fallback_used,
        refusal_category=result.refusal_category,
        usage=UsageOut(
            input_tokens=result.usage.input_tokens,
            output_tokens=result.usage.output_tokens,
            cache_read_input_tokens=result.usage.cache_read_input_tokens,
            cache_creation_input_tokens=result.usage.cache_creation_input_tokens,
        ),
        estimated_cost_usd=cost,
        latency_ms=latency_ms,
        warnings=result.warnings,
    )
