"""AI catalog (models, tools, templates) and model-provider connection status."""

import json
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.agents.templates import TEMPLATES
from app.ai.anthropic_provider import NOT_CONFIGURED_MESSAGE
from app.ai.catalog import MODELS
from app.ai.provider import ModelProvider
from app.api.deps import OrgContext, PrincipalDep, get_redis, require_role
from app.api.v1.routes.agents import get_model_provider
from app.core.logging import get_logger
from app.models.organization import MembershipRole
from app.schemas.agents import (
    AgentTemplateOut,
    AiCatalogOut,
    ModelOut,
    ProviderStatusOut,
    ToolOut,
)
from app.schemas.errors import error_responses
from app.tools.builtin import TOOLS

router = APIRouter(prefix="/ai", tags=["ai"])
logger = get_logger("nexus.ai")

STATUS_CACHE_KEY = "nexus:ai:provider-status:anthropic"
STATUS_CACHE_SECONDS = 300

ProviderDep = Annotated[ModelProvider, Depends(get_model_provider)]
RedisDep = Annotated[Redis, Depends(get_redis)]


async def _cached_status(redis: Redis) -> dict[str, object] | None:
    try:
        raw = await redis.get(STATUS_CACHE_KEY)
    except RedisError:
        return None
    return json.loads(raw) if raw else None


def _status_out(provider: ModelProvider, cached: dict[str, object] | None) -> ProviderStatusOut:
    if not provider.configured:
        return ProviderStatusOut(
            provider=provider.provider_id,
            configured=False,
            reachable=None,
            detail=NOT_CONFIGURED_MESSAGE,
            checked_at=None,
        )
    if cached is None:
        return ProviderStatusOut(
            provider=provider.provider_id,
            configured=True,
            reachable=None,
            detail="Configured. Connection not checked yet.",
            checked_at=None,
        )
    return ProviderStatusOut.model_validate(cached)


@router.get(
    "/catalog",
    response_model=AiCatalogOut,
    responses=error_responses(401),
    summary="Models, tools and agent templates available to agents, plus provider status",
)
async def read_catalog(
    _principal: PrincipalDep, provider: ProviderDep, redis: RedisDep
) -> AiCatalogOut:
    return AiCatalogOut(
        provider=_status_out(provider, await _cached_status(redis)),
        models=[
            ModelOut(
                id=m.id,
                provider=m.provider,
                display_name=m.display_name,
                description=m.description,
                context_window=m.context_window,
                max_output_tokens=m.max_output_tokens,
                efforts=list(m.efforts),
                default_effort=m.default_effort,
                supports_temperature=m.supports_temperature,
                input_usd_per_mtok=m.input_usd_per_mtok,
                output_usd_per_mtok=m.output_usd_per_mtok,
            )
            for m in MODELS
        ],
        tools=[
            ToolOut(
                name=t.name,
                title=t.title,
                description=t.description,
                category=t.category,
                level=int(t.level),
                kind=t.kind,
            )
            for t in TOOLS.all()
        ],
        templates=[
            AgentTemplateOut(
                agent_type=t.type,
                name=t.name,
                description=t.description,
                icon=t.icon,
                responsibilities=list(t.responsibilities),
                instructions=t.instructions,
                tools=list(t.tools),
                model_id=t.model_id,
                effort=t.effort,
                notes=list(t.notes),
            )
            for t in TEMPLATES
        ],
    )


AdminDep = Annotated[OrgContext, Depends(require_role(MembershipRole.ADMIN))]


@router.post(
    "/provider/check",
    response_model=ProviderStatusOut,
    responses=error_responses(401, 403, 404),
    summary="Verify the Claude connection now (no tokens are spent)",
)
async def check_provider(
    _ctx: AdminDep, provider: ProviderDep, redis: RedisDep
) -> ProviderStatusOut:
    status = await provider.check()
    out = ProviderStatusOut(
        provider=status.provider,
        configured=status.configured,
        reachable=status.reachable,
        detail=status.detail,
        checked_at=datetime.now(UTC) if status.configured else None,
    )
    if status.configured:
        try:
            await redis.set(STATUS_CACHE_KEY, out.model_dump_json(), ex=STATUS_CACHE_SECONDS)
        except RedisError:
            logger.warning("ai.provider_status_cache_unavailable")
    return out
