"""Agent registry operations. All functions take a *tenant* session scoped to the
organization, so PostgreSQL RLS enforces isolation and admin-only writes."""

import uuid
from dataclasses import dataclass
from typing import TYPE_CHECKING

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.templates import AgentType, get_template
from app.ai.catalog import get_model
from app.ai.provider import GenerationResult
from app.ai.router import fit_template_config
from app.core.config import Settings
from app.core.errors import ConflictError, NotFoundError
from app.models.agent import Agent, AgentStatus, AgentVersion, UsageRecord
from app.models.organization import Organization
from app.schemas.agents import (
    AgentConfig,
    AgentCreate,
    AgentDetail,
    AgentOut,
    AgentSummary,
    AgentUpdate,
    AgentVersionOut,
)
from app.services import audit, plans

if TYPE_CHECKING:
    from app.api.deps import RequestContext

NAME_TAKEN = "An agent with this name already exists in this organization."


def _detail(agent: Agent, version: AgentVersion) -> AgentDetail:
    return AgentDetail(
        **AgentOut.model_validate(agent).model_dump(),
        config=AgentVersionOut.model_validate(version),
    )


def _version_row(
    agent: Agent, version: int, config: AgentConfig, user_id: uuid.UUID, note: str | None
) -> AgentVersion:
    model = get_model(config.model_id)
    assert model is not None  # noqa: S101 - AgentConfig validated it
    return AgentVersion(
        organization_id=agent.organization_id,
        agent_id=agent.id,
        version=version,
        instructions=config.instructions,
        model_provider=model.provider,
        model_id=config.model_id,
        effort=config.effort,
        temperature=config.temperature,
        tools=config.tools,
        limits=config.limits.model_dump(),
        routing_mode=config.routing_mode,
        change_note=note,
        created_by_id=user_id,
    )


async def list_agents(session: AsyncSession) -> list[AgentSummary]:
    rows = (
        await session.execute(
            select(Agent, AgentVersion)
            .join(
                AgentVersion,
                (AgentVersion.agent_id == Agent.id)
                & (AgentVersion.version == Agent.current_version),
            )
            .order_by(Agent.status, Agent.name)
        )
    ).all()
    return [
        AgentSummary(
            **AgentOut.model_validate(agent).model_dump(),
            model_id=version.model_id,
            effort=version.effort,
            tool_count=len(version.tools),
            routing_mode=version.routing_mode,
        )
        for agent, version in rows
    ]


async def _get_agent(session: AsyncSession, agent_id: uuid.UUID, *, lock: bool = False) -> Agent:
    query = select(Agent).where(Agent.id == agent_id)
    if lock:
        query = query.with_for_update()
    agent = await session.scalar(query)
    if agent is None:
        raise NotFoundError("Agent not found.")
    return agent


async def _get_version(session: AsyncSession, agent: Agent, version: int) -> AgentVersion:
    row = await session.scalar(
        select(AgentVersion).where(
            AgentVersion.agent_id == agent.id, AgentVersion.version == version
        )
    )
    if row is None:  # pragma: no cover - guarded by constraints
        raise NotFoundError("Agent version not found.")
    return row


async def get_agent(session: AsyncSession, agent_id: uuid.UUID) -> AgentDetail:
    agent = await _get_agent(session, agent_id)
    return _detail(agent, await _get_version(session, agent, agent.current_version))


async def create_agent(
    session: AsyncSession,
    *,
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
    data: AgentCreate,
    ctx: "RequestContext",
    source: str = "custom",
) -> AgentDetail:
    await plans.require_room(session, organization_id, "agents")
    agent = Agent(
        organization_id=organization_id,
        name=data.name,
        description=data.description,
        icon=data.icon,
        agent_type=data.agent_type,
        status=AgentStatus.ACTIVE,
        current_version=1,
        created_by_id=user_id,
    )
    try:
        async with session.begin_nested():
            session.add(agent)
            await session.flush()
    except IntegrityError as exc:
        raise ConflictError(NAME_TAKEN) from exc

    version = _version_row(agent, 1, data.config, user_id, "Initial version")
    session.add(version)
    await session.flush()
    audit.record(
        session,
        action="agent.created",
        ctx=ctx,
        actor_user_id=user_id,
        organization_id=organization_id,
        resource_type="agent",
        resource_id=agent.id,
        details={"name": agent.name, "agent_type": agent.agent_type.value, "source": source},
    )
    await session.commit()
    return _detail(agent, version)


async def create_from_template(
    session: AsyncSession,
    *,
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
    agent_type: AgentType,
    name: str | None,
    ctx: "RequestContext",
    settings: Settings | None = None,
) -> AgentDetail:
    template = get_template(agent_type)
    if template is None:
        raise NotFoundError("Template not found.")
    model_id, effort, tools = template.model_id, template.effort, list(template.tools)
    if settings is not None:
        model_id, effort, tools = fit_template_config(model_id, effort, tools, settings)
    data = AgentCreate(
        name=name or template.name,
        description=template.description,
        icon=template.icon,
        agent_type=template.type,
        config=AgentConfig(
            instructions=template.instructions,
            model_id=model_id,
            effort=effort,
            tools=tools,
            routing_mode="adaptive",
        ),
    )
    return await create_agent(
        session,
        organization_id=organization_id,
        user_id=user_id,
        data=data,
        ctx=ctx,
        source=f"template:{agent_type.value}",
    )


async def update_agent(
    session: AsyncSession,
    *,
    agent_id: uuid.UUID,
    user_id: uuid.UUID,
    data: AgentUpdate,
    ctx: "RequestContext",
) -> AgentDetail:
    agent = await _get_agent(session, agent_id, lock=True)
    changes: dict[str, dict[str, str]] = {}
    for field in ("name", "description", "icon", "status"):
        new = getattr(data, field)
        old = getattr(agent, field)
        if new is not None and new != old:
            changes[field] = {
                "from": str(getattr(old, "value", old)),
                "to": str(getattr(new, "value", new)),
            }
            setattr(agent, field, new)
    if changes:
        try:
            async with session.begin_nested():
                await session.flush()
        except IntegrityError as exc:
            raise ConflictError(NAME_TAKEN) from exc
        action = "agent.updated"
        if set(changes) == {"status"}:
            action = "agent.enabled" if agent.status == AgentStatus.ACTIVE else "agent.disabled"
        audit.record(
            session,
            action=action,
            ctx=ctx,
            actor_user_id=user_id,
            organization_id=agent.organization_id,
            resource_type="agent",
            resource_id=agent.id,
            details={"name": agent.name, "changes": changes},
        )
        await session.commit()
    return _detail(agent, await _get_version(session, agent, agent.current_version))


async def create_version(
    session: AsyncSession,
    *,
    agent_id: uuid.UUID,
    user_id: uuid.UUID,
    config: AgentConfig,
    change_note: str | None,
    ctx: "RequestContext",
) -> AgentDetail:
    # Row lock serialises concurrent edits so version numbers never collide.
    agent = await _get_agent(session, agent_id, lock=True)
    previous = await _get_version(session, agent, agent.current_version)
    version = _version_row(agent, agent.current_version + 1, config, user_id, change_note)
    session.add(version)
    agent.current_version = version.version
    await session.flush()
    audit.record(
        session,
        action="agent.version_created",
        ctx=ctx,
        actor_user_id=user_id,
        organization_id=agent.organization_id,
        resource_type="agent",
        resource_id=agent.id,
        details={
            "name": agent.name,
            "version": version.version,
            "change_note": change_note,
            "changed": sorted(_changed_fields(previous, version)),
        },
    )
    await session.commit()
    return _detail(agent, version)


def _changed_fields(old: AgentVersion, new: AgentVersion) -> set[str]:
    fields = (
        "instructions",
        "model_id",
        "effort",
        "temperature",
        "tools",
        "limits",
        "routing_mode",
    )
    return {f for f in fields if getattr(old, f) != getattr(new, f)}


async def list_versions(session: AsyncSession, agent_id: uuid.UUID) -> list[AgentVersionOut]:
    agent = await _get_agent(session, agent_id)
    rows = (
        await session.scalars(
            select(AgentVersion)
            .where(AgentVersion.agent_id == agent.id)
            .order_by(AgentVersion.version.desc())
        )
    ).all()
    return [AgentVersionOut.model_validate(row) for row in rows]


@dataclass(frozen=True, slots=True)
class RunnableAgent:
    agent: Agent
    version: AgentVersion
    organization_name: str


async def load_runnable(session: AsyncSession, agent_id: uuid.UUID) -> RunnableAgent:
    agent = await _get_agent(session, agent_id)
    version = await _get_version(session, agent, agent.current_version)
    org = await session.scalar(select(Organization).where(Organization.id == agent.organization_id))
    assert org is not None  # noqa: S101 - same tenant, visible under RLS
    return RunnableAgent(agent=agent, version=version, organization_name=org.name)


async def record_test_run(
    session: AsyncSession,
    *,
    runnable: RunnableAgent,
    user_id: uuid.UUID,
    result: GenerationResult,
    latency_ms: int,
    input_chars: int,
    ctx: "RequestContext",
) -> None:
    agent, version = runnable.agent, runnable.version
    answered = get_model(result.model_id)
    session.add(
        UsageRecord(
            organization_id=agent.organization_id,
            agent_id=agent.id,
            agent_version=version.version,
            user_id=user_id,
            source="agent_test_run",
            provider=answered.provider if answered else version.model_provider,
            model_id=result.model_id,
            input_tokens=result.usage.input_tokens,
            output_tokens=result.usage.output_tokens,
            cache_read_input_tokens=result.usage.cache_read_input_tokens,
            cache_creation_input_tokens=result.usage.cache_creation_input_tokens,
        )
    )
    audit.record(
        session,
        action="agent.test_run",
        ctx=ctx,
        actor_user_id=user_id,
        organization_id=agent.organization_id,
        resource_type="agent",
        resource_id=agent.id,
        # Prompt and output text are not copied into the audit log.
        details={
            "name": agent.name,
            "version": version.version,
            "model_id": result.model_id,
            "fallback_used": result.fallback_used,
            "stop_reason": result.stop_reason,
            "input_chars": input_chars,
            "input_tokens": result.usage.input_tokens,
            "output_tokens": result.usage.output_tokens,
            "latency_ms": latency_ms,
        },
    )
    await session.commit()
