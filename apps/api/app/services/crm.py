"""CRM: contacts, deals, interactions, referrals and their deterministic summaries.

All functions take a tenant (RLS) session for the organization. Totals are exact
integer sums per currency, computed in SQL from stored records; nothing is
estimated or converted between currencies.
"""

import uuid
from collections import defaultdict
from collections.abc import Iterable
from datetime import UTC, date, datetime, timedelta
from typing import TYPE_CHECKING, Any

from sqlalchemy import Select, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, ConflictError, NotFoundError
from app.models.crm import (
    Contact,
    ContactStage,
    Deal,
    DealStage,
    Interaction,
    InteractionKind,
    Referral,
    ReferralDirection,
    ReferralStatus,
)
from app.models.organization import Membership
from app.models.user import User
from app.schemas.crm import (
    ContactCreate,
    ContactDetail,
    ContactOut,
    ContactPage,
    ContactRef,
    ContactUpdate,
    DealCreate,
    DealOut,
    DealUpdate,
    FollowUp,
    InteractionCreate,
    InteractionOut,
    MoneyTotal,
    PartnerTally,
    PipelineSummary,
    ReferralCreate,
    ReferralOut,
    ReferralSummary,
    ReferralUpdate,
    StageSummary,
)
from app.schemas.tasks import PersonRef
from app.services import audit

if TYPE_CHECKING:
    from app.api.deps import OrgContext, RequestContext

OPEN_STAGES = [s for s in DealStage if not s.closed]


# --- helpers --------------------------------------------------------------


async def _people(session: AsyncSession, ids: Iterable[uuid.UUID | None]) -> dict[uuid.UUID, str]:
    wanted = {i for i in ids if i}
    if not wanted:
        return {}
    rows = await session.execute(select(User.id, User.full_name).where(User.id.in_(wanted)))
    return {row[0]: row[1] for row in rows.all()}


class InvalidCrmInputError(AppError):
    """Input that is well-formed but not acceptable (a future date, a self-referral)."""

    status_code = 422
    code = "invalid_input"


def latest_calendar_date() -> date:
    """The latest date anywhere on Earth right now (UTC+14). A date the user picks in
    their own time zone is never "in the future" relative to this."""
    return (datetime.now(UTC) + timedelta(hours=14)).date()


def _person(people: dict[uuid.UUID, str], user_id: uuid.UUID | None) -> PersonRef | None:
    return PersonRef(id=user_id, full_name=people[user_id]) if user_id in people else None


def _totals(rows: Iterable[tuple[str, int | None]]) -> list[MoneyTotal]:
    sums: dict[str, int] = defaultdict(int)
    for currency, amount in rows:
        if amount is not None:
            sums[currency] += int(amount)
    return [MoneyTotal(currency=c, amount_minor=a) for c, a in sorted(sums.items())]


async def _check_owner(
    session: AsyncSession, org: "OrgContext", owner_id: uuid.UUID | None
) -> None:
    if owner_id is None:
        return
    found = await session.scalar(
        select(Membership.user_id).where(
            Membership.user_id == owner_id, Membership.organization_id == org.organization_id
        )
    )
    if found is None:
        raise NotFoundError("The owner must be a member of this organization.")


def _record(
    session: AsyncSession,
    org: "OrgContext",
    ctx: "RequestContext",
    action: str,
    resource_type: str,
    resource_id: uuid.UUID,
    details: dict[str, Any] | None = None,
) -> None:
    audit.record(
        session,
        action=action,
        ctx=ctx,
        actor_user_id=org.principal.user_id,
        organization_id=org.organization_id,
        resource_type=resource_type,
        resource_id=resource_id,
        details=details,
    )


# --- contacts -------------------------------------------------------------


async def _contacts_out(session: AsyncSession, contacts: list[Contact]) -> list[ContactOut]:
    ids = [c.id for c in contacts]
    last: dict[uuid.UUID, datetime] = {}
    open_deals: dict[uuid.UUID, int] = {}
    if ids:
        last = {
            row[0]: row[1]
            for row in (
                await session.execute(
                    select(Interaction.contact_id, func.max(Interaction.occurred_at))
                    .where(Interaction.contact_id.in_(ids))
                    .group_by(Interaction.contact_id)
                )
            ).all()
        }
        open_deals = {
            row[0]: int(row[1])
            for row in (
                await session.execute(
                    select(Deal.contact_id, func.count())
                    .where(Deal.contact_id.in_(ids), Deal.stage.in_(OPEN_STAGES))
                    .group_by(Deal.contact_id)
                )
            ).all()
        }
    people = await _people(session, (c.owner_id for c in contacts))
    return [
        ContactOut(
            id=c.id,
            full_name=c.full_name,
            email=c.email,
            phone=c.phone,
            company=c.company,
            job_title=c.job_title,
            stage=c.stage,
            source=c.source,
            notes=c.notes,
            next_follow_up_on=c.next_follow_up_on,
            owner=_person(people, c.owner_id),
            last_interaction_at=last.get(c.id),
            open_deal_count=open_deals.get(c.id, 0),
            created_at=c.created_at,
            updated_at=c.updated_at,
        )
        for c in contacts
    ]


async def _get_contact(session: AsyncSession, contact_id: uuid.UUID) -> Contact:
    contact = await session.scalar(select(Contact).where(Contact.id == contact_id))
    if contact is None:
        raise NotFoundError("Contact not found.")
    return contact


def _search(query: Select[Any], q: str | None) -> Select[Any]:
    if not q:
        return query
    pattern = f"%{q.strip().replace('%', '').replace('_', '')}%"
    return query.where(
        or_(
            Contact.full_name.ilike(pattern),
            Contact.email.ilike(pattern),
            Contact.company.ilike(pattern),
        )
    )


async def list_contacts(
    session: AsyncSession,
    *,
    q: str | None,
    stage: ContactStage | None,
    limit: int,
    offset: int,
) -> ContactPage:
    base = select(Contact)
    if stage is not None:
        base = base.where(Contact.stage == stage)
    base = _search(base, q)
    total = await session.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = list(
        (
            await session.scalars(
                base.order_by(Contact.full_name, Contact.id).limit(limit).offset(offset)
            )
        ).all()
    )
    return ContactPage(items=await _contacts_out(session, rows), total=int(total))


async def get_contact_record(session: AsyncSession, contact_id: uuid.UUID) -> Contact:
    return await _get_contact(session, contact_id)


async def get_contact(session: AsyncSession, contact_id: uuid.UUID) -> ContactDetail:
    contact = await _get_contact(session, contact_id)
    base = (await _contacts_out(session, [contact]))[0]
    interactions = list(
        (
            await session.scalars(
                select(Interaction)
                .where(Interaction.contact_id == contact.id)
                .order_by(Interaction.occurred_at.desc())
                .limit(200)
            )
        ).all()
    )
    deals = list(
        (
            await session.scalars(
                select(Deal).where(Deal.contact_id == contact.id).order_by(Deal.created_at.desc())
            )
        ).all()
    )
    referrals = list(
        (
            await session.scalars(
                select(Referral)
                .where(
                    or_(
                        Referral.partner_contact_id == contact.id,
                        Referral.referred_contact_id == contact.id,
                    )
                )
                .order_by(Referral.referred_on.desc())
            )
        ).all()
    )
    return ContactDetail(
        **base.model_dump(),
        interactions=await _interactions_out(session, interactions),
        deals=await _deals_out(session, deals),
        referrals=await _referrals_out(session, referrals),
    )


async def create_contact(
    session: AsyncSession, *, org: "OrgContext", data: ContactCreate, ctx: "RequestContext"
) -> ContactOut:
    await _check_owner(session, org, data.owner_id)
    contact = Contact(
        organization_id=org.organization_id,
        created_by_id=org.principal.user_id,
        **data.model_dump(),
    )
    session.add(contact)
    try:
        await session.flush()
    except IntegrityError as exc:
        await session.rollback()
        raise ConflictError("A contact with this email already exists.") from exc
    _record(
        session,
        org,
        ctx,
        "crm.contact_created",
        "contact",
        contact.id,
        {"stage": contact.stage.value},
    )
    await session.commit()
    return (await _contacts_out(session, [contact]))[0]


async def update_contact(
    session: AsyncSession,
    *,
    org: "OrgContext",
    contact_id: uuid.UUID,
    data: ContactUpdate,
    ctx: "RequestContext",
) -> ContactOut:
    contact = await _get_contact(session, contact_id)
    changes = data.model_dump(exclude_unset=True)
    required = {"full_name", "stage", "source", "notes"}
    changes = {k: v for k, v in changes.items() if not (k in required and v is None)}
    if "owner_id" in changes:
        await _check_owner(session, org, changes["owner_id"])
    for key, value in changes.items():
        setattr(contact, key, value)
    contact.updated_at = datetime.now(UTC)
    try:
        await session.flush()
    except IntegrityError as exc:
        await session.rollback()
        raise ConflictError("A contact with this email already exists.") from exc
    if changes:
        _record(
            session,
            org,
            ctx,
            "crm.contact_updated",
            "contact",
            contact.id,
            {"changed": sorted(changes)},
        )
    await session.commit()
    return (await _contacts_out(session, [contact]))[0]


async def delete_contact(
    session: AsyncSession, *, org: "OrgContext", contact_id: uuid.UUID, ctx: "RequestContext"
) -> None:
    contact = await _get_contact(session, contact_id)
    in_referrals = await session.scalar(
        select(func.count())
        .select_from(Referral)
        .where(
            or_(
                Referral.partner_contact_id == contact.id,
                Referral.referred_contact_id == contact.id,
            )
        )
    )
    if in_referrals:
        raise ConflictError("This contact appears in referrals. Delete those referrals first.")
    from app.models.finance import Invoice

    has_invoices = await session.scalar(
        select(func.count()).select_from(Invoice).where(Invoice.contact_id == contact.id)
    )
    if has_invoices:
        raise ConflictError("This contact has invoices, which are kept for your records.")
    _record(
        session, org, ctx, "crm.contact_deleted", "contact", contact.id, {"name": contact.full_name}
    )
    await session.delete(contact)
    await session.commit()


async def follow_ups(session: AsyncSession, *, within_days: int) -> list[FollowUp]:
    today = datetime.now(UTC).date()
    rows = list(
        (
            await session.scalars(
                select(Contact)
                .where(
                    Contact.next_follow_up_on.is_not(None),
                    Contact.next_follow_up_on <= today + timedelta(days=within_days),
                )
                .order_by(Contact.next_follow_up_on, Contact.full_name)
                .limit(200)
            )
        ).all()
    )
    out = await _contacts_out(session, rows)
    return [
        FollowUp(contact=c, due_on=c.next_follow_up_on, overdue=c.next_follow_up_on < today)
        for c in out
        if c.next_follow_up_on is not None
    ]


# --- interactions ---------------------------------------------------------


async def _interactions_out(
    session: AsyncSession, interactions: list[Interaction]
) -> list[InteractionOut]:
    people = await _people(session, (i.created_by_id for i in interactions))
    return [
        InteractionOut(
            id=i.id,
            contact_id=i.contact_id,
            kind=i.kind,
            occurred_at=i.occurred_at,
            summary=i.summary,
            recorded_by_agent=i.recorded_by_agent,
            task_id=i.task_id,
            created_by=_person(people, i.created_by_id),
            created_at=i.created_at,
        )
        for i in interactions
    ]


async def add_interaction(
    session: AsyncSession,
    *,
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
    contact_id: uuid.UUID,
    data: InteractionCreate,
    agent_name: str | None = None,
    task_id: uuid.UUID | None = None,
) -> Interaction:
    """Adds to the caller's transaction (also used by the agent tool)."""
    contact = await _get_contact(session, contact_id)
    occurred_at = data.occurred_at or datetime.now(UTC)
    if occurred_at > datetime.now(UTC) + timedelta(minutes=5):
        raise InvalidCrmInputError("An interaction cannot be in the future.")
    interaction = Interaction(
        organization_id=organization_id,
        contact_id=contact.id,
        kind=data.kind,
        occurred_at=occurred_at,
        summary=data.summary,
        recorded_by_agent=agent_name,
        task_id=task_id,
        created_by_id=user_id,
    )
    session.add(interaction)
    await session.flush()
    return interaction


async def log_interaction(
    session: AsyncSession,
    *,
    org: "OrgContext",
    contact_id: uuid.UUID,
    data: InteractionCreate,
    ctx: "RequestContext",
) -> InteractionOut:
    interaction = await add_interaction(
        session,
        organization_id=org.organization_id,
        user_id=org.principal.user_id,
        contact_id=contact_id,
        data=data,
    )
    _record(
        session,
        org,
        ctx,
        "crm.interaction_logged",
        "contact",
        contact_id,
        {"kind": data.kind.value},
    )
    await session.commit()
    return (await _interactions_out(session, [interaction]))[0]


# --- deals ----------------------------------------------------------------


async def _deals_out(session: AsyncSession, deals: list[Deal]) -> list[DealOut]:
    names: dict[uuid.UUID, str] = {}
    contact_ids = {d.contact_id for d in deals}
    if contact_ids:
        names = {
            row[0]: row[1]
            for row in (
                await session.execute(
                    select(Contact.id, Contact.full_name).where(Contact.id.in_(contact_ids))
                )
            ).all()
        }
    people = await _people(session, (d.owner_id for d in deals))
    return [
        DealOut(
            id=d.id,
            contact_id=d.contact_id,
            contact_name=names.get(d.contact_id, "Unknown contact"),
            title=d.title,
            stage=d.stage,
            amount_minor=d.amount_minor,
            currency=d.currency,
            expected_close_on=d.expected_close_on,
            closed_at=d.closed_at,
            lost_reason=d.lost_reason,
            owner=_person(people, d.owner_id),
            created_at=d.created_at,
            updated_at=d.updated_at,
        )
        for d in deals
    ]


async def _get_deal(session: AsyncSession, deal_id: uuid.UUID) -> Deal:
    deal = await session.scalar(select(Deal).where(Deal.id == deal_id))
    if deal is None:
        raise NotFoundError("Deal not found.")
    return deal


async def list_deals(
    session: AsyncSession, *, stage: DealStage | None, contact_id: uuid.UUID | None, limit: int
) -> list[DealOut]:
    query = select(Deal).order_by(Deal.updated_at.desc()).limit(limit)
    if stage is not None:
        query = query.where(Deal.stage == stage)
    if contact_id is not None:
        query = query.where(Deal.contact_id == contact_id)
    return await _deals_out(session, list((await session.scalars(query)).all()))


async def create_deal(
    session: AsyncSession, *, org: "OrgContext", data: DealCreate, ctx: "RequestContext"
) -> DealOut:
    await _get_contact(session, data.contact_id)
    await _check_owner(session, org, data.owner_id)
    deal = Deal(
        organization_id=org.organization_id,
        created_by_id=org.principal.user_id,
        closed_at=datetime.now(UTC) if data.stage.closed else None,
        **data.model_dump(),
    )
    session.add(deal)
    await session.flush()
    _record(session, org, ctx, "crm.deal_created", "deal", deal.id, {"stage": deal.stage.value})
    await session.commit()
    return (await _deals_out(session, [deal]))[0]


async def update_deal(
    session: AsyncSession,
    *,
    org: "OrgContext",
    deal_id: uuid.UUID,
    data: DealUpdate,
    ctx: "RequestContext",
) -> DealOut:
    deal = await _get_deal(session, deal_id)
    changes = data.model_dump(exclude_unset=True)
    changes = {
        k: v for k, v in changes.items() if not (k in {"title", "stage", "currency"} and v is None)
    }
    if "owner_id" in changes:
        await _check_owner(session, org, changes["owner_id"])
    previous = deal.stage
    for key, value in changes.items():
        setattr(deal, key, value)
    if deal.stage != previous:
        deal.closed_at = datetime.now(UTC) if deal.stage.closed else None
        if deal.stage != DealStage.LOST and "lost_reason" not in changes:
            deal.lost_reason = None
    deal.updated_at = datetime.now(UTC)
    if changes:
        details: dict[str, Any] = {"changed": sorted(changes)}
        if deal.stage != previous:
            details["stage"] = {"from": previous.value, "to": deal.stage.value}
        _record(session, org, ctx, "crm.deal_updated", "deal", deal.id, details)
    await session.commit()
    return (await _deals_out(session, [deal]))[0]


async def delete_deal(
    session: AsyncSession, *, org: "OrgContext", deal_id: uuid.UUID, ctx: "RequestContext"
) -> None:
    deal = await _get_deal(session, deal_id)
    _record(session, org, ctx, "crm.deal_deleted", "deal", deal.id, {"title": deal.title})
    await session.delete(deal)
    await session.commit()


async def pipeline_summary(session: AsyncSession) -> PipelineSummary:
    rows = (
        await session.execute(
            select(
                Deal.stage,
                Deal.currency,
                func.count(),
                func.count(Deal.amount_minor),
                func.sum(Deal.amount_minor),
            ).group_by(Deal.stage, Deal.currency)
        )
    ).all()
    by_stage: dict[DealStage, list[tuple[str, int, int, int | None]]] = defaultdict(list)
    for stage, currency, count, priced, total in rows:
        by_stage[stage].append((currency, int(count), int(priced), total))

    def totals(entries: list[tuple[str, int, int, int | None]]) -> list[MoneyTotal]:
        return _totals((c, int(t) if t is not None else None) for c, _, _, t in entries)

    stages = [
        StageSummary(
            stage=stage,
            count=sum(e[1] for e in by_stage.get(stage, [])),
            unpriced=sum(e[1] - e[2] for e in by_stage.get(stage, [])),
            totals=totals(by_stage.get(stage, [])),
        )
        for stage in DealStage
    ]
    open_entries = [e for s in OPEN_STAGES for e in by_stage.get(s, [])]
    won = next(s.count for s in stages if s.stage == DealStage.WON)
    lost = next(s.count for s in stages if s.stage == DealStage.LOST)
    return PipelineSummary(
        stages=stages,
        open_count=sum(e[1] for e in open_entries),
        open_totals=totals(open_entries),
        won_count=won,
        lost_count=lost,
        win_rate=won / (won + lost) if won + lost else None,
    )


# --- referrals ------------------------------------------------------------


async def _contact_refs(
    session: AsyncSession, ids: Iterable[uuid.UUID]
) -> dict[uuid.UUID, ContactRef]:
    wanted = set(ids)
    if not wanted:
        return {}
    rows = await session.execute(
        select(Contact.id, Contact.full_name, Contact.company).where(Contact.id.in_(wanted))
    )
    return {r[0]: ContactRef(id=r[0], full_name=r[1], company=r[2]) for r in rows.all()}


async def _referrals_out(session: AsyncSession, referrals: list[Referral]) -> list[ReferralOut]:
    refs = await _contact_refs(
        session,
        [r.partner_contact_id for r in referrals] + [r.referred_contact_id for r in referrals],
    )
    people = await _people(session, (r.created_by_id for r in referrals))
    return [
        ReferralOut(
            id=r.id,
            direction=r.direction,
            partner=refs[r.partner_contact_id],
            referred=refs[r.referred_contact_id],
            chapter=r.chapter,
            status=r.status,
            amount_minor=r.amount_minor,
            currency=r.currency,
            referred_on=r.referred_on,
            notes=r.notes,
            created_by=_person(people, r.created_by_id),
            created_at=r.created_at,
            updated_at=r.updated_at,
        )
        for r in referrals
    ]


async def _get_referral(session: AsyncSession, referral_id: uuid.UUID) -> Referral:
    referral = await session.scalar(select(Referral).where(Referral.id == referral_id))
    if referral is None:
        raise NotFoundError("Referral not found.")
    return referral


async def list_referrals(
    session: AsyncSession,
    *,
    direction: ReferralDirection | None,
    status: ReferralStatus | None,
    limit: int,
) -> list[ReferralOut]:
    query = (
        select(Referral)
        .order_by(Referral.referred_on.desc(), Referral.created_at.desc())
        .limit(limit)
    )
    if direction is not None:
        query = query.where(Referral.direction == direction)
    if status is not None:
        query = query.where(Referral.status == status)
    return await _referrals_out(session, list((await session.scalars(query)).all()))


async def create_referral(
    session: AsyncSession, *, org: "OrgContext", data: ReferralCreate, ctx: "RequestContext"
) -> ReferralOut:
    if data.partner_contact_id == data.referred_contact_id:
        raise InvalidCrmInputError("The partner and the referred contact must be different people.")
    await _get_contact(session, data.partner_contact_id)
    referred = await _get_contact(session, data.referred_contact_id)
    if data.referred_on > latest_calendar_date():
        raise InvalidCrmInputError("A referral date cannot be in the future.")
    referral = Referral(
        organization_id=org.organization_id,
        created_by_id=org.principal.user_id,
        **data.model_dump(),
    )
    session.add(referral)
    await session.flush()
    # The referral is part of the referred contact's history.
    await add_interaction(
        session,
        organization_id=org.organization_id,
        user_id=org.principal.user_id,
        contact_id=referred.id,
        data=InteractionCreate(
            kind=InteractionKind.REFERRAL,
            occurred_at=min(
                datetime.combine(data.referred_on, datetime.min.time(), UTC), datetime.now(UTC)
            ),
            summary=(
                "Referral received from a partner."
                if data.direction == ReferralDirection.RECEIVED
                else "Referred to a partner."
            )
            + (f" Chapter: {data.chapter}." if data.chapter else ""),
        ),
    )
    _record(
        session,
        org,
        ctx,
        "crm.referral_created",
        "referral",
        referral.id,
        {"direction": data.direction.value, "status": data.status.value},
    )
    await session.commit()
    return (await _referrals_out(session, [referral]))[0]


async def update_referral(
    session: AsyncSession,
    *,
    org: "OrgContext",
    referral_id: uuid.UUID,
    data: ReferralUpdate,
    ctx: "RequestContext",
) -> ReferralOut:
    referral = await _get_referral(session, referral_id)
    changes = {
        k: v
        for k, v in data.model_dump(exclude_unset=True).items()
        if not (k in {"status", "currency", "notes"} and v is None)
    }
    previous = referral.status
    for key, value in changes.items():
        setattr(referral, key, value)
    referral.updated_at = datetime.now(UTC)
    if changes:
        details: dict[str, Any] = {"changed": sorted(changes)}
        if referral.status != previous:
            details["status"] = {"from": previous.value, "to": referral.status.value}
        _record(session, org, ctx, "crm.referral_updated", "referral", referral.id, details)
    await session.commit()
    return (await _referrals_out(session, [referral]))[0]


async def delete_referral(
    session: AsyncSession, *, org: "OrgContext", referral_id: uuid.UUID, ctx: "RequestContext"
) -> None:
    referral = await _get_referral(session, referral_id)
    _record(session, org, ctx, "crm.referral_deleted", "referral", referral.id)
    await session.delete(referral)
    await session.commit()


async def referral_summary(session: AsyncSession, *, since: date | None) -> ReferralSummary:
    query = select(Referral)
    if since is not None:
        query = query.where(Referral.referred_on >= since)
    referrals = list((await session.scalars(query)).all())
    given = [r for r in referrals if r.direction == ReferralDirection.GIVEN]
    received = [r for r in referrals if r.direction == ReferralDirection.RECEIVED]

    def converted(items: list[Referral]) -> list[Referral]:
        return [r for r in items if r.status == ReferralStatus.CONVERTED]

    tallies: dict[uuid.UUID, dict[str, int]] = defaultdict(
        lambda: {"given": 0, "received": 0, "converted_received": 0}
    )
    for r in referrals:
        tally = tallies[r.partner_contact_id]
        tally[r.direction.value] += 1
        if r.direction == ReferralDirection.RECEIVED and r.status == ReferralStatus.CONVERTED:
            tally["converted_received"] += 1
    refs = await _contact_refs(session, tallies.keys())
    partners = sorted(
        (PartnerTally(partner=refs[pid], **t) for pid, t in tallies.items()),
        key=lambda p: (-(p.given + p.received), p.partner.full_name),
    )
    return ReferralSummary(
        given=len(given),
        received=len(received),
        converted_given=len(converted(given)),
        converted_received=len(converted(received)),
        business_from_received=_totals((r.currency, r.amount_minor) for r in converted(received)),
        business_from_given=_totals((r.currency, r.amount_minor) for r in converted(given)),
        partners=partners[:20],
    )
