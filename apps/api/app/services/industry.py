"""Applying an industry pack to an organization (see app.agents.industry)."""

from typing import TYPE_CHECKING

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents import service as agent_service
from app.agents.industry import PACKS, IndustryPack, get_pack
from app.agents.templates import AgentTemplate, AgentType, get_template
from app.ai.router import fit_template_config
from app.core.config import Settings
from app.core.errors import NotFoundError
from app.models.agent import Agent
from app.models.workflow import Workflow, WorkflowTrigger
from app.schemas.agents import AgentConfig, AgentCreate
from app.schemas.industry import IndustryPackOut, PackAgentOut, PackApplied, PackWorkflowOut
from app.schemas.workflows import WorkflowCreate, WorkflowStep
from app.services import audit, plans
from app.services import workflows as workflow_service

if TYPE_CHECKING:
    from app.api.deps import OrgContext, RequestContext


def _template(agent_type: AgentType) -> AgentTemplate:
    template = get_template(agent_type)
    if template is None:  # packs only reference built-in templates (unit-tested)
        raise LookupError(f"No built-in template for {agent_type}")
    return template


def _template_name(agent_type: AgentType) -> str:
    return _template(agent_type).name


def describe(pack: IndustryPack) -> IndustryPackOut:
    return IndustryPackOut(
        key=pack.key,
        name=pack.name,
        description=pack.description,
        agents=[PackAgentOut(type=a.type, name=_template_name(a.type)) for a in pack.agents],
        workflows=[
            PackWorkflowOut(name=w.name, description=w.description, steps=len(w.steps))
            for w in pack.workflows
        ],
    )


def list_packs() -> list[IndustryPackOut]:
    return [describe(pack) for pack in PACKS]


async def apply_pack(
    session: AsyncSession,
    *,
    org: "OrgContext",
    key: str,
    settings: Settings,
    ctx: "RequestContext",
) -> PackApplied:
    pack = get_pack(key)
    if pack is None:
        raise NotFoundError("Industry pack not found.")
    names = {a.type: _template_name(a.type) for a in pack.agents}
    rows = await session.execute(select(Agent.name, Agent.id).where(Agent.name.in_(names.values())))
    existing_agents = {name: agent_id for name, agent_id in rows.all()}
    existing_workflows = set(
        (
            await session.scalars(
                select(Workflow.name).where(Workflow.name.in_([w.name for w in pack.workflows]))
            )
        ).all()
    )
    new_agents = [a for a in pack.agents if names[a.type] not in existing_agents]
    new_workflows = [w for w in pack.workflows if w.name not in existing_workflows]
    # Check the whole pack fits the plan before creating anything.
    if new_agents:
        await plans.require_room(session, org.organization_id, "agents", adding=len(new_agents))
    if new_workflows:
        await plans.require_room(
            session, org.organization_id, "workflows", adding=len(new_workflows)
        )

    agent_ids = {t: existing_agents[n] for t, n in names.items() if n in existing_agents}
    for pack_agent in new_agents:
        template = _template(pack_agent.type)
        model_id, effort, tools = fit_template_config(
            template.model_id, template.effort, list(template.tools), settings
        )
        detail = await agent_service.create_agent(
            session,
            organization_id=org.organization_id,
            user_id=org.principal.user_id,
            data=AgentCreate(
                name=template.name,
                description=template.description,
                icon=template.icon,
                agent_type=template.type,
                config=AgentConfig(
                    instructions=f"{template.instructions}\n\nIndustry focus: {pack_agent.focus}",
                    model_id=model_id,
                    effort=effort,
                    tools=tools,
                    routing_mode="adaptive",
                ),
            ),
            ctx=ctx,
            source=f"industry:{pack.key}",
        )
        agent_ids[pack_agent.type] = detail.id

    for pack_workflow in new_workflows:
        await workflow_service.create_workflow(
            session,
            org=org,
            data=WorkflowCreate(
                name=pack_workflow.name,
                description=pack_workflow.description,
                trigger_type=WorkflowTrigger.MANUAL,
                steps=[
                    WorkflowStep(
                        name=step.name, agent_id=agent_ids[step.agent], instruction=step.instruction
                    )
                    for step in pack_workflow.steps
                ],
            ),
            settings=settings,
            ctx=ctx,
        )

    result = PackApplied(
        agents_created=[names[a.type] for a in new_agents],
        agents_reused=[n for n in names.values() if n in existing_agents],
        workflows_created=[w.name for w in new_workflows],
        workflows_skipped=sorted(existing_workflows),
    )
    audit.record(
        session,
        action="industry_pack.applied",
        ctx=ctx,
        actor_user_id=org.principal.user_id,
        organization_id=org.organization_id,
        details={"pack": pack.key, **result.model_dump()},
    )
    await session.commit()
    return result
