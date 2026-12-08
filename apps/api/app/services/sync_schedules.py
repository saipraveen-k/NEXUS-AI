"""Recurring HubSpot and QuickBooks imports: configuration (admins) and the worker's runner.

A due schedule runs the same import an admin can start by hand, as the admin who saved the
schedule. Before each run the worker checks that this person is still an admin of the
organization (and has two-factor sign-in if the organization requires it); otherwise the
schedule is switched off with the reason shown. Imports only add and fill records.
"""

import uuid
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.errors import NotFoundError
from app.core.logging import get_logger
from app.db.session import system_session, tenant_session
from app.models.integration import IntegrationSyncSchedule
from app.models.organization import Membership, MembershipRole, Organization
from app.models.user import User
from app.schemas.organizations import OrganizationPolicy
from app.schemas.sync_schedules import SyncScheduleIn, SyncScheduleOut
from app.services import audit, imports

if TYPE_CHECKING:
    from app.api.deps import OrgContext, RequestContext

logger = get_logger("nexus.sync_schedules")
SCHEDULED_PROVIDERS = ("hubspot", "quickbooks")
BATCH = 5


async def _out(session: AsyncSession, schedule: IntegrationSyncSchedule) -> SyncScheduleOut:
    run_as = (
        await session.scalar(select(User.full_name).where(User.id == schedule.run_as_id))
        if schedule.run_as_id
        else None
    )
    return SyncScheduleOut(
        provider=schedule.provider,
        enabled=schedule.enabled,
        interval_hours=schedule.interval_hours,
        lookback_days=schedule.lookback_days,
        next_run_at=schedule.next_run_at,
        last_run_at=schedule.last_run_at,
        last_error=schedule.last_error,
        run_as=run_as,
    )


def _check_provider(provider: str) -> None:
    if provider not in SCHEDULED_PROVIDERS:
        raise NotFoundError("Only HubSpot and QuickBooks imports can be scheduled.")


async def get_schedule(session: AsyncSession, provider: str) -> SyncScheduleOut | None:
    _check_provider(provider)
    schedule = await session.scalar(
        select(IntegrationSyncSchedule).where(IntegrationSyncSchedule.provider == provider)
    )
    return await _out(session, schedule) if schedule else None


async def save_schedule(
    session: AsyncSession,
    *,
    org: "OrgContext",
    provider: str,
    data: SyncScheduleIn,
    ctx: "RequestContext",
) -> SyncScheduleOut:
    """Create or change the schedule. Saving makes the caller the admin imports run as and
    clears any earlier error; the first run is one interval from now."""
    _check_provider(provider)
    now = datetime.now(UTC)
    schedule = await session.scalar(
        select(IntegrationSyncSchedule).where(IntegrationSyncSchedule.provider == provider)
    )
    if schedule is None:
        schedule = IntegrationSyncSchedule(organization_id=org.organization_id, provider=provider)
        session.add(schedule)
    schedule.enabled = data.enabled
    schedule.interval_hours = data.interval_hours
    schedule.lookback_days = data.lookback_days
    schedule.next_run_at = now + timedelta(hours=data.interval_hours)
    schedule.run_as_id = org.principal.user_id
    schedule.last_error = None
    await session.flush()
    audit.record(
        session,
        action="integration.sync_scheduled",
        ctx=ctx,
        actor_user_id=org.principal.user_id,
        organization_id=org.organization_id,
        resource_type="integration_sync_schedule",
        resource_id=schedule.id,
        details={"provider": provider, **data.model_dump()},
    )
    await session.commit()
    return await _out(session, schedule)


async def delete_schedule(
    session: AsyncSession, *, org: "OrgContext", provider: str, ctx: "RequestContext"
) -> None:
    _check_provider(provider)
    schedule = await session.scalar(
        select(IntegrationSyncSchedule).where(IntegrationSyncSchedule.provider == provider)
    )
    if schedule is None:
        raise NotFoundError("No import schedule is set.")
    audit.record(
        session,
        action="integration.sync_unscheduled",
        ctx=ctx,
        actor_user_id=org.principal.user_id,
        organization_id=org.organization_id,
        resource_type="integration_sync_schedule",
        resource_id=schedule.id,
        details={"provider": provider},
    )
    await session.delete(schedule)
    await session.commit()


# --- worker -------------------------------------------------------------------------


async def _claim(factory: async_sessionmaker[AsyncSession], now: datetime) -> list[uuid.UUID]:
    """Take due schedules and move their next run forward first, so a failing import
    can't retry in a tight loop."""
    async with system_session(factory) as session:
        rows = (
            await session.scalars(
                select(IntegrationSyncSchedule)
                .where(
                    IntegrationSyncSchedule.enabled.is_(True),
                    IntegrationSyncSchedule.next_run_at <= now,
                )
                .order_by(IntegrationSyncSchedule.next_run_at)
                .limit(BATCH)
                .with_for_update(skip_locked=True)
            )
        ).all()
        for schedule in rows:
            schedule.next_run_at = now + timedelta(hours=schedule.interval_hours)
            schedule.last_run_at = now
        await session.commit()
        return [s.id for s in rows]


async def _runner_problem(session: AsyncSession, schedule: IntegrationSyncSchedule) -> str | None:
    """Why the saved admin can't run imports any more, if so."""
    if schedule.run_as_id is None:
        return "The admin who set this schedule no longer has an account."
    role = await session.scalar(
        select(Membership.role).where(
            Membership.user_id == schedule.run_as_id,
            Membership.organization_id == schedule.organization_id,
        )
    )
    if role is None or not role.at_least(MembershipRole.ADMIN):
        return "The admin who set this schedule is no longer an admin here."
    user = await session.get(User, schedule.run_as_id)
    org = await session.get(Organization, schedule.organization_id)
    policy = OrganizationPolicy.model_validate((org.settings if org else None) or {})
    if user is None or not user.is_active:
        return "The admin who set this schedule no longer has an active account."
    if policy.require_two_factor and user.mfa_enabled_at is None:
        return (
            "The admin who set this schedule needs two-factor sign-in, which this "
            "organization requires."
        )
    return None


async def _run_one(
    factory: async_sessionmaker[AsyncSession], settings: Settings, schedule_id: uuid.UUID
) -> str:
    from app.api.deps import OrgContext, Principal
    from app.runtime.workflows import WORKER_CONTEXT

    async with system_session(factory) as session:
        schedule = await session.get(IntegrationSyncSchedule, schedule_id)
        if schedule is None:
            return "gone"
        problem = await _runner_problem(session, schedule)
        if problem:
            schedule.enabled = False
            schedule.last_error = problem
            await session.commit()
            return "disabled"
        user = await session.get(User, schedule.run_as_id)
        assert user is not None  # checked above  # noqa: S101
        provider, organization_id, lookback = (
            schedule.provider,
            schedule.organization_id,
            schedule.lookback_days,
        )
        org = OrgContext(
            principal=Principal(
                user_id=user.id,
                session_id=uuid.uuid4(),  # no browser session: the worker acts for them
                email=user.email,
                email_verified=user.email_verified_at is not None,
                mfa_enabled=user.mfa_enabled_at is not None,
            ),
            organization_id=organization_id,
            role=MembershipRole.ADMIN,
        )

    async with tenant_session(
        factory, user_id=org.principal.user_id, organization_id=organization_id
    ) as session:
        if provider == "hubspot":
            run = await imports.import_hubspot(
                session, org=org, settings=settings, ctx=WORKER_CONTEXT, scheduled=True
            )
        else:
            today = datetime.now(UTC).date()
            run = await imports.import_quickbooks(
                session,
                org=org,
                settings=settings,
                ctx=WORKER_CONTEXT,
                start=today - timedelta(days=lookback),
                end=today,
                scheduled=True,
            )
        error = run.error

    async with system_session(factory) as session:
        schedule = await session.get(IntegrationSyncSchedule, schedule_id)
        if schedule is not None:
            schedule.last_error = error
            await session.commit()
    return run.status


async def run_due_syncs(
    factory: async_sessionmaker[AsyncSession], settings: Settings, *, now: datetime | None = None
) -> dict[str, int]:
    """Run every due scheduled import. Returns counts by outcome."""
    outcomes: dict[str, int] = {}
    for schedule_id in await _claim(factory, now or datetime.now(UTC)):
        try:
            outcome = await _run_one(factory, settings, schedule_id)
        except Exception:
            logger.exception("sync_schedule.failed", schedule_id=str(schedule_id))
            outcome = "error"
            async with system_session(factory) as session:
                schedule = await session.get(IntegrationSyncSchedule, schedule_id)
                if schedule is not None:
                    schedule.last_error = "The scheduled import failed unexpectedly."
                    await session.commit()
        outcomes[outcome] = outcomes.get(outcome, 0) + 1
    return outcomes
