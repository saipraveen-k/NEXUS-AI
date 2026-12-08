"""Plan usage and limit checks. Every check counts real rows in the caller's organization."""

import uuid
from datetime import UTC, datetime
from typing import Literal

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.plans import PLAN_LABELS, PLAN_LIMITS, Plan
from app.models.agent import Agent, UsageRecord
from app.models.invitation import Invitation
from app.models.knowledge import KnowledgeDocument
from app.models.organization import Membership, Organization
from app.models.workflow import Workflow
from app.schemas.plans import PlanCounts, PlanUsageOut

Resource = Literal["members", "agents", "workflows", "documents"]

_NOUNS: dict[Resource, str] = {
    "members": "members (including pending invitations)",
    "agents": "agents",
    "workflows": "workflows",
    "documents": "knowledge documents",
}


class PlanLimitError(AppError):
    status_code = 403
    code = "plan_limit_reached"


def month_bounds(now: datetime) -> tuple[datetime, datetime]:
    start = now.astimezone(UTC).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    end = (
        start.replace(year=start.year + 1, month=1)
        if start.month == 12
        else start.replace(month=start.month + 1)
    )
    return start, end


async def plan_of(session: AsyncSession, organization_id: uuid.UUID) -> Plan:
    value = await session.scalar(
        select(Organization.plan).where(Organization.id == organization_id)
    )
    return Plan(value) if value else Plan.FREE


async def _count(session: AsyncSession, organization_id: uuid.UUID, resource: Resource) -> int:
    if resource == "members":
        members = await session.scalar(
            select(func.count())
            .select_from(Membership)
            .where(Membership.organization_id == organization_id)
        )
        pending = await session.scalar(
            select(func.count())
            .select_from(Invitation)
            .where(
                Invitation.organization_id == organization_id,
                Invitation.accepted_at.is_(None),
                Invitation.revoked_at.is_(None),
                Invitation.expires_at > func.now(),
            )
        )
        return int(members or 0) + int(pending or 0)
    column = {
        "agents": Agent.organization_id,
        "workflows": Workflow.organization_id,
        "documents": KnowledgeDocument.organization_id,
    }[resource]
    count = await session.scalar(select(func.count()).where(column == organization_id))
    return int(count or 0)


async def tokens_this_month(
    session: AsyncSession, organization_id: uuid.UUID, now: datetime | None = None
) -> int:
    start, _ = month_bounds(now or datetime.now(UTC))
    total = await session.scalar(
        select(
            func.coalesce(func.sum(UsageRecord.input_tokens + UsageRecord.output_tokens), 0)
        ).where(UsageRecord.organization_id == organization_id, UsageRecord.created_at >= start)
    )
    return int(total or 0)


async def require_room(
    session: AsyncSession, organization_id: uuid.UUID, resource: Resource, *, adding: int = 1
) -> None:
    """Refuse the action if it would take the organization past its plan's limit.

    A transaction-scoped advisory lock serialises concurrent checks for the same organization
    and resource, so two requests can't both take the last slot."""
    await session.execute(
        text("SELECT pg_advisory_xact_lock(hashtext(:key))"),
        {"key": f"plan:{organization_id}:{resource}"},
    )
    plan = await plan_of(session, organization_id)
    limit = getattr(PLAN_LIMITS[plan], resource)
    if await _count(session, organization_id, resource) + adding > limit:
        raise PlanLimitError(
            f"The {PLAN_LABELS[plan]} plan allows {limit:,} {_NOUNS[resource]}. "
            "Remove some or ask your NEXUS AI operator to change the plan.",
            details={"resource": resource, "limit": limit, "plan": plan.value},
        )


async def require_tokens(
    session: AsyncSession, organization_id: uuid.UUID, now: datetime | None = None
) -> None:
    """Refuse new model work once this month's recorded token usage reaches the plan limit."""
    plan = await plan_of(session, organization_id)
    limit = PLAN_LIMITS[plan].monthly_tokens
    if await tokens_this_month(session, organization_id, now) >= limit:
        raise PlanLimitError(
            f"This organization used its {limit:,} model tokens for this month on the "
            f"{PLAN_LABELS[plan]} plan. Usage resets on the 1st (UTC), or ask your NEXUS AI "
            "operator to change the plan.",
            details={"resource": "monthly_tokens", "limit": limit, "plan": plan.value},
        )


async def usage(
    session: AsyncSession, organization_id: uuid.UUID, now: datetime | None = None
) -> PlanUsageOut:
    now = now or datetime.now(UTC)
    plan = await plan_of(session, organization_id)
    start, end = month_bounds(now)
    return PlanUsageOut(
        plan=plan,
        label=PLAN_LABELS[plan],
        limits=PlanCounts(**PLAN_LIMITS[plan].as_dict()),
        used=PlanCounts(
            members=await _count(session, organization_id, "members"),
            agents=await _count(session, organization_id, "agents"),
            workflows=await _count(session, organization_id, "workflows"),
            documents=await _count(session, organization_id, "documents"),
            monthly_tokens=await tokens_this_month(session, organization_id, now),
        ),
        period_start=start,
        period_end=end,
        billing_connected=False,
    )
