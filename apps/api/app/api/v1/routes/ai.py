"""AI catalog (models, tools, templates) and model-provider connection status."""

import json
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.agents.templates import TEMPLATES
from app.ai.catalog import MODELS
from app.ai.provider import NO_PROVIDER_MESSAGE, ModelProvider, ProviderStatus
from app.ai.router import ProviderRouter, summarize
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

STATUS_CACHE_KEY = "nexus:ai:provider-status:v2"
STATUS_CACHE_SECONDS = 300

ProviderDep = Annotated[ModelProvider, Depends(get_model_provider)]
RedisDep = Annotated[Redis, Depends(get_redis)]


async def _cached_statuses(redis: Redis) -> dict[str, dict[str, object]]:
    try:
        raw = await redis.get(STATUS_CACHE_KEY)
    except RedisError:
        return {}
    return json.loads(raw) if raw else {}


def _unchecked(provider: ModelProvider) -> list[ProviderStatus]:
    if isinstance(provider, ProviderRouter):
        return provider.statuses()
    detail = (
        "Configured. Connection not checked yet." if provider.configured else NO_PROVIDER_MESSAGE
    )
    return [ProviderStatus(provider.provider_id, provider.configured, None, detail)]


def _to_out(status: ProviderStatus, checked_at: datetime | None) -> ProviderStatusOut:
    return ProviderStatusOut(
        provider=status.provider,
        configured=status.configured,
        reachable=status.reachable,
        detail=status.detail,
        checked_at=checked_at,
    )


def _statuses_out(
    provider: ModelProvider, cached: dict[str, dict[str, object]]
) -> list[ProviderStatusOut]:
    out: list[ProviderStatusOut] = []
    for status in _unchecked(provider):
        hit = cached.get(status.provider)
        # A cached check only counts while the provider is still configured.
        if status.configured and hit is not None:
            out.append(ProviderStatusOut.model_validate(hit))
        else:
            out.append(_to_out(status, None))
    return out


def _summary_out(statuses: list[ProviderStatusOut]) -> ProviderStatusOut:
    summary = summarize(
        [ProviderStatus(s.provider, s.configured, s.reachable, s.detail) for s in statuses]
    )
    checked = [s.checked_at for s in statuses if s.configured and s.checked_at is not None]
    return _to_out(summary, max(checked) if checked else None)


@router.get(
    "/catalog",
    response_model=AiCatalogOut,
    responses=error_responses(401),
    summary="Models, tools and agent templates available to agents, plus provider status",
)
async def read_catalog(
    _principal: PrincipalDep, provider: ProviderDep, redis: RedisDep
) -> AiCatalogOut:
    statuses = _statuses_out(provider, await _cached_statuses(redis))
    return AiCatalogOut(
        provider=_summary_out(statuses),
        providers=statuses,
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
    summary="Verify every configured AI provider now (no tokens are spent)",
)
async def check_provider(
    _ctx: AdminDep, provider: ProviderDep, redis: RedisDep
) -> ProviderStatusOut:
    now = datetime.now(UTC)
    if isinstance(provider, ProviderRouter):
        checked = await provider.check_all()
    else:
        checked = [await provider.check()]
    statuses = [_to_out(s, now if s.configured else None) for s in checked]
    cache = {s.provider: s.model_dump(mode="json") for s in statuses if s.configured}
    if cache:
        try:
            await redis.set(STATUS_CACHE_KEY, json.dumps(cache), ex=STATUS_CACHE_SECONDS)
        except RedisError:
            logger.warning("ai.provider_status_cache_unavailable")
    return _summary_out(statuses)
