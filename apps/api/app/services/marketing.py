"""Marketing: campaigns, content review and scheduling, and recorded results.

Content moves idea -> draft -> in_review -> approved -> scheduled -> published.
Only admins approve, and an approval is bound to the content hash the reviewer saw:
editing approved or scheduled content returns it to draft, and the database refuses
approved, scheduled or published content whose hash no longer matches its approval.

NEXUS does not post to social networks or send email itself. "Published" records that a
person published the approved content, with when and where. Results are entered by
people, with their source; nothing is estimated.
"""

import uuid
from collections import defaultdict
from collections.abc import Iterable
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any

from sqlalchemy import Select, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, ConflictError, NotFoundError
from app.models.marketing import (
    Campaign,
    CampaignStatus,
    Content,
    ContentStatus,
    Result,
    content_hash,
)
from app.models.organization import Membership
from app.models.user import User
from app.schemas.crm import MoneyTotal
from app.schemas.marketing import (
    CampaignCreate,
    CampaignOut,
    CampaignRef,
    CampaignUpdate,
    ContentCreate,
    ContentDetail,
    ContentOut,
    ContentUpdate,
    MarketingOverview,
    PublishRecord,
    ResultCreate,
    ResultOut,
    ResultTotals,
    ReviewDecision,
)
from app.schemas.tasks import PersonRef
from app.services import audit

if TYPE_CHECKING:
    from app.api.deps import OrgContext, RequestContext

APPROVED_STATES = (ContentStatus.APPROVED, ContentStatus.SCHEDULED)
EDITABLE_STATES = (
    ContentStatus.IDEA,
    ContentStatus.DRAFT,
    ContentStatus.IN_REVIEW,
    ContentStatus.APPROVED,
    ContentStatus.SCHEDULED,
)


class InvalidMarketingInputError(AppError):
    status_code = 422
    code = "invalid_input"


def _now() -> datetime:
    return datetime.now(UTC)


# --- helpers ----------------------------------------------------------------------


async def _people(session: AsyncSession, ids: Iterable[uuid.UUID | None]) -> dict[uuid.UUID, str]:
    wanted = {i for i in ids if i}
    if not wanted:
        return {}
    rows = await session.execute(select(User.id, User.full_name).where(User.id.in_(wanted)))
    return {row[0]: row[1] for row in rows.all()}


def _person(people: dict[uuid.UUID, str], user_id: uuid.UUID | None) -> PersonRef | None:
    return PersonRef(id=user_id, full_name=people[user_id]) if user_id in people else None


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


def totals(results: Iterable[Result]) -> ResultTotals:
    """Exact sums of recorded results. A measure nobody recorded stays ``None``."""
    entries = 0
    sums: dict[str, int | None] = {"impressions": None, "clicks": None, "conversions": None}
    ctr_impressions = ctr_clicks = 0
    spend: dict[str, int] = defaultdict(int)
    for r in results:
        entries += 1
        for field in sums:
            value = getattr(r, field)
            if value is not None:
                sums[field] = (sums[field] or 0) + value
        if r.impressions is not None and r.clicks is not None:
            ctr_impressions += r.impressions
            ctr_clicks += r.clicks
        if r.spend_minor is not None:
            spend[r.currency] += r.spend_minor
    return ResultTotals(
        entries=entries,
        impressions=sums["impressions"],
        clicks=sums["clicks"],
        conversions=sums["conversions"],
        click_through_bps=(ctr_clicks * 10_000) // ctr_impressions if ctr_impressions else None,
        spend=[MoneyTotal(currency=c, amount_minor=a) for c, a in sorted(spend.items())],
    )


# --- campaigns --------------------------------------------------------------------


async def _campaigns_out(session: AsyncSession, campaigns: list[Campaign]) -> list[CampaignOut]:
    if not campaigns:
        return []
    ids = [c.id for c in campaigns]
    counts: dict[uuid.UUID | None, dict[str, int]] = defaultdict(dict)
    for campaign_id, status, count in (
        await session.execute(
            select(Content.campaign_id, Content.status, func.count())
            .where(Content.campaign_id.in_(ids))
            .group_by(Content.campaign_id, Content.status)
        )
    ).all():
        counts[campaign_id][status.value] = int(count)
    results: dict[uuid.UUID | None, list[Result]] = defaultdict(list)
    for campaign_id, result in (
        await session.execute(
            select(Content.campaign_id, Result)
            .join(Content, Content.id == Result.content_id)
            .where(Content.campaign_id.in_(ids))
        )
    ).all():
        results[campaign_id].append(result)
    people = await _people(session, (c.owner_id for c in campaigns))
    return [
        CampaignOut(
            id=c.id,
            name=c.name,
            objective=c.objective,
            status=c.status,
            start_on=c.start_on,
            end_on=c.end_on,
            budget_minor=c.budget_minor,
            currency=c.currency,
            owner=_person(people, c.owner_id),
            content_counts=counts.get(c.id, {}),
            results=totals(results.get(c.id, [])),
            created_at=c.created_at,
            updated_at=c.updated_at,
        )
        for c in campaigns
    ]


async def list_campaigns(
    session: AsyncSession, *, status: CampaignStatus | None = None
) -> list[CampaignOut]:
    query = select(Campaign).order_by(
        Campaign.start_on.desc().nulls_last(), Campaign.created_at.desc()
    )
    if status:
        query = query.where(Campaign.status == status)
    return await _campaigns_out(session, list((await session.scalars(query.limit(500))).all()))


async def _get_campaign(session: AsyncSession, campaign_id: uuid.UUID) -> Campaign:
    campaign = await session.scalar(select(Campaign).where(Campaign.id == campaign_id))
    if campaign is None:
        raise NotFoundError("Campaign not found.")
    return campaign


async def get_campaign(session: AsyncSession, campaign_id: uuid.UUID) -> CampaignOut:
    return (await _campaigns_out(session, [await _get_campaign(session, campaign_id)]))[0]


def _check_dates(campaign: Campaign) -> None:
    if campaign.start_on and campaign.end_on and campaign.end_on < campaign.start_on:
        raise InvalidMarketingInputError("The end date cannot be before the start date.")


async def _commit_name(session: AsyncSession) -> None:
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise ConflictError("A campaign with this name already exists.") from exc


async def create_campaign(
    session: AsyncSession, *, org: "OrgContext", data: CampaignCreate, ctx: "RequestContext"
) -> CampaignOut:
    await _check_owner(session, org, data.owner_id)
    campaign = Campaign(
        organization_id=org.organization_id,
        created_by_id=org.principal.user_id,
        **data.model_dump(),
    )
    _check_dates(campaign)
    session.add(campaign)
    try:
        await session.flush()
    except IntegrityError as exc:
        await session.rollback()
        raise ConflictError("A campaign with this name already exists.") from exc
    _record(session, org, ctx, "marketing.campaign_created", "campaign", campaign.id)
    await _commit_name(session)
    return await get_campaign(session, campaign.id)


async def update_campaign(
    session: AsyncSession,
    *,
    org: "OrgContext",
    campaign_id: uuid.UUID,
    data: CampaignUpdate,
    ctx: "RequestContext",
) -> CampaignOut:
    campaign = await _get_campaign(session, campaign_id)
    changes = data.model_dump(exclude_unset=True)
    if "owner_id" in changes:
        await _check_owner(session, org, changes["owner_id"])
    for field, value in changes.items():
        if value is None and field in ("name", "status", "currency", "objective"):
            continue
        setattr(campaign, field, value)
    _check_dates(campaign)
    _record(
        session,
        org,
        ctx,
        "marketing.campaign_updated",
        "campaign",
        campaign.id,
        {"fields": sorted(changes)},
    )
    await _commit_name(session)
    return await get_campaign(session, campaign.id)


async def delete_campaign(
    session: AsyncSession, *, org: "OrgContext", campaign_id: uuid.UUID, ctx: "RequestContext"
) -> None:
    campaign = await _get_campaign(session, campaign_id)
    used = await session.scalar(
        select(func.count()).select_from(Content).where(Content.campaign_id == campaign.id)
    )
    if used:
        raise ConflictError(
            "This campaign has content. Move or delete the content first, or archive the campaign."
        )
    _record(
        session,
        org,
        ctx,
        "marketing.campaign_deleted",
        "campaign",
        campaign.id,
        {"name": campaign.name},
    )
    await session.delete(campaign)
    await session.commit()


# --- content ------------------------------------------------------------------------


async def _content_out(session: AsyncSession, items: list[Content]) -> list[ContentOut]:
    if not items:
        return []
    campaign_ids = {i.campaign_id for i in items if i.campaign_id}
    campaigns = (
        {
            row[0]: row[1]
            for row in (
                await session.execute(
                    select(Campaign.id, Campaign.name).where(Campaign.id.in_(campaign_ids))
                )
            ).all()
        }
        if campaign_ids
        else {}
    )
    people = await _people(
        session, [i.created_by_id for i in items] + [i.approved_by_id for i in items]
    )
    return [
        ContentOut(
            id=i.id,
            campaign=(
                CampaignRef(id=i.campaign_id, name=campaigns[i.campaign_id])
                if i.campaign_id in campaigns
                else None
            ),
            channel=i.channel,
            title=i.title,
            body=i.body,
            status=i.status,
            content_hash=i.content_hash,
            approved_by=_person(people, i.approved_by_id),
            approved_at=i.approved_at,
            approval_outdated=i.approved_hash is not None and i.approved_hash != i.content_hash,
            review_note=i.review_note,
            scheduled_for=i.scheduled_for,
            published_at=i.published_at,
            published_url=i.published_url,
            agent_name=i.agent_name,
            created_by=_person(people, i.created_by_id),
            created_at=i.created_at,
            updated_at=i.updated_at,
        )
        for i in items
    ]


def _content_filters(
    query: Select[Any],
    *,
    campaign_id: uuid.UUID | None,
    status: ContentStatus | None,
    channel: str | None,
    start: datetime | None,
    end: datetime | None,
    q: str | None,
) -> Select[Any]:
    if campaign_id:
        query = query.where(Content.campaign_id == campaign_id)
    if status:
        query = query.where(Content.status == status)
    if channel:
        query = query.where(Content.channel == channel)
    when = func.coalesce(Content.published_at, Content.scheduled_for)
    if start:
        query = query.where(when >= start)
    if end:
        query = query.where(when < end)
    if q:
        pattern = f"%{q.replace('%', r'\%').replace('_', r'\_')}%"
        query = query.where(or_(Content.title.ilike(pattern), Content.body.ilike(pattern)))
    return query


async def list_content(
    session: AsyncSession,
    *,
    campaign_id: uuid.UUID | None = None,
    status: ContentStatus | None = None,
    channel: str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    q: str | None = None,
    limit: int = 200,
) -> list[ContentOut]:
    """Content, newest first. ``start``/``end`` filter by publish time, else schedule time."""
    query = _content_filters(
        select(Content),
        campaign_id=campaign_id,
        status=status,
        channel=channel,
        start=start,
        end=end,
        q=q.strip() if q else None,
    ).order_by(Content.updated_at.desc())
    return await _content_out(session, list((await session.scalars(query.limit(limit))).all()))


async def _get_content(
    session: AsyncSession, content_id: uuid.UUID, *, lock: bool = False
) -> Content:
    query = select(Content).where(Content.id == content_id)
    item = await session.scalar(query)
    if item is not None and lock:
        # Published rows fail the update policy for non-admins, so locking hides them:
        # report that clearly instead of "not found".
        item = await session.scalar(query.with_for_update())
        if item is None:
            raise ConflictError("Published content is a record and can't be changed.")
    if item is None:
        raise NotFoundError("Content not found.")
    return item


async def _results(session: AsyncSession, content_ids: list[uuid.UUID]) -> list[Result]:
    return list(
        (
            await session.scalars(
                select(Result)
                .where(Result.content_id.in_(content_ids))
                .order_by(Result.period_start.desc(), Result.created_at.desc())
            )
        ).all()
    )


async def get_content(session: AsyncSession, content_id: uuid.UUID) -> ContentDetail:
    item = await _get_content(session, content_id)
    [out] = await _content_out(session, [item])
    results = await _results(session, [item.id])
    people = await _people(session, (r.created_by_id for r in results))
    return ContentDetail(
        **out.model_dump(),
        results=[
            ResultOut(
                id=r.id,
                content_id=r.content_id,
                period_start=r.period_start,
                period_end=r.period_end,
                impressions=r.impressions,
                clicks=r.clicks,
                conversions=r.conversions,
                spend_minor=r.spend_minor,
                currency=r.currency,
                source=r.source,
                note=r.note,
                created_by=_person(people, r.created_by_id),
                created_at=r.created_at,
            )
            for r in results
        ],
        totals=totals(results),
    )


async def _check_campaign(session: AsyncSession, campaign_id: uuid.UUID | None) -> None:
    if campaign_id is not None:
        await _get_campaign(session, campaign_id)


async def add_content(
    session: AsyncSession,
    *,
    organization_id: uuid.UUID,
    user_id: uuid.UUID | None,
    data: ContentCreate,
    agent_name: str | None = None,
    task_id: uuid.UUID | None = None,
) -> Content:
    """Add content (flushed, not committed). Agent drafts carry the agent's name."""
    await _check_campaign(session, data.campaign_id)
    item = Content(
        organization_id=organization_id,
        campaign_id=data.campaign_id,
        channel=data.channel.value,
        title=data.title,
        body=data.body,
        status=data.status,
        content_hash=content_hash(data.channel.value, data.title, data.body),
        agent_name=agent_name,
        task_id=task_id,
        created_by_id=user_id,
    )
    session.add(item)
    await session.flush()
    return item


async def create_content(
    session: AsyncSession, *, org: "OrgContext", data: ContentCreate, ctx: "RequestContext"
) -> ContentOut:
    item = await add_content(
        session, organization_id=org.organization_id, user_id=org.principal.user_id, data=data
    )
    _record(
        session,
        org,
        ctx,
        "marketing.content_created",
        "marketing_content",
        item.id,
        {"channel": item.channel},
    )
    await session.commit()
    return (await _content_out(session, [item]))[0]


async def update_content(
    session: AsyncSession,
    *,
    org: "OrgContext",
    content_id: uuid.UUID,
    data: ContentUpdate,
    ctx: "RequestContext",
) -> ContentOut:
    item = await _get_content(session, content_id, lock=True)
    if item.status not in EDITABLE_STATES:
        raise ConflictError(f"{item.status.value.capitalize()} content can't be edited.")
    changes = data.model_dump(exclude_unset=True)
    if "campaign_id" in changes:
        await _check_campaign(session, changes["campaign_id"])
        item.campaign_id = changes["campaign_id"]
    for field in ("channel", "title", "body"):
        if changes.get(field) is not None:
            setattr(item, field, str(changes[field]))
    new_hash = content_hash(item.channel, item.title, item.body)
    approval_lost = new_hash != item.content_hash and item.status in APPROVED_STATES
    item.content_hash = new_hash
    if approval_lost:
        # The approval covered different content: it must be reviewed again.
        item.status = ContentStatus.DRAFT
        item.scheduled_for = None
    _record(
        session,
        org,
        ctx,
        "marketing.content_updated",
        "marketing_content",
        item.id,
        {"fields": sorted(changes), "approval_revoked": approval_lost},
    )
    await session.commit()
    return (await _content_out(session, [item]))[0]


async def submit_for_review(
    session: AsyncSession, *, org: "OrgContext", content_id: uuid.UUID, ctx: "RequestContext"
) -> ContentOut:
    item = await _get_content(session, content_id, lock=True)
    if item.status not in (ContentStatus.IDEA, ContentStatus.DRAFT):
        raise ConflictError(f"This content is {item.status.value.replace('_', ' ')}.")
    if not item.body.strip():
        raise InvalidMarketingInputError("Write the content before submitting it for review.")
    item.status = ContentStatus.IN_REVIEW
    item.review_note = None
    _record(session, org, ctx, "marketing.content_submitted", "marketing_content", item.id)
    await session.commit()
    return (await _content_out(session, [item]))[0]


async def review(
    session: AsyncSession,
    *,
    org: "OrgContext",
    content_id: uuid.UUID,
    decision: ReviewDecision,
    ctx: "RequestContext",
) -> ContentOut:
    """Approve or send back content (admins). The approval is bound to the hash reviewed."""
    item = await _get_content(session, content_id, lock=True)
    if item.status != ContentStatus.IN_REVIEW:
        raise ConflictError("Only content in review can be approved or sent back.")
    if decision.content_hash != item.content_hash:
        raise ConflictError("The content changed since you opened it. Review the latest version.")
    if decision.approve:
        item.status = ContentStatus.APPROVED
        item.approved_hash = item.content_hash
        item.approved_by_id = org.principal.user_id
        item.approved_at = _now()
    else:
        if not decision.note:
            raise InvalidMarketingInputError("Say what should change when sending content back.")
        item.status = ContentStatus.DRAFT
    item.review_note = decision.note or None
    _record(
        session,
        org,
        ctx,
        "marketing.content_approved" if decision.approve else "marketing.content_returned",
        "marketing_content",
        item.id,
        {"content_hash": item.content_hash, "note": decision.note},
    )
    await session.commit()
    return (await _content_out(session, [item]))[0]


def _require_valid_approval(item: Content) -> None:
    if item.status not in APPROVED_STATES or item.approved_hash != item.content_hash:
        raise ConflictError("This content needs an approval for its current version first.")


async def schedule(
    session: AsyncSession,
    *,
    org: "OrgContext",
    content_id: uuid.UUID,
    scheduled_for: datetime | None,
    ctx: "RequestContext",
) -> ContentOut:
    """Plan when approved content goes out (a calendar entry; NEXUS does not post it)."""
    item = await _get_content(session, content_id, lock=True)
    _require_valid_approval(item)
    if scheduled_for is None:
        item.status = ContentStatus.APPROVED
        item.scheduled_for = None
    else:
        if scheduled_for <= _now():
            raise InvalidMarketingInputError("Choose a time in the future.")
        item.status = ContentStatus.SCHEDULED
        item.scheduled_for = scheduled_for
    _record(
        session,
        org,
        ctx,
        "marketing.content_scheduled",
        "marketing_content",
        item.id,
        {"scheduled_for": scheduled_for.isoformat() if scheduled_for else None},
    )
    await session.commit()
    return (await _content_out(session, [item]))[0]


async def record_published(
    session: AsyncSession,
    *,
    org: "OrgContext",
    content_id: uuid.UUID,
    data: PublishRecord,
    ctx: "RequestContext",
) -> ContentOut:
    item = await _get_content(session, content_id, lock=True)
    _require_valid_approval(item)
    published_at = data.published_at or _now()
    if published_at.tzinfo is None:
        raise InvalidMarketingInputError("Include a time zone offset.")
    if published_at > _now() + timedelta(minutes=5):
        raise InvalidMarketingInputError("The publication time cannot be in the future.")
    item.status = ContentStatus.PUBLISHED
    item.published_at = published_at
    item.published_url = str(data.url) if data.url else None
    _record(
        session,
        org,
        ctx,
        "marketing.content_published",
        "marketing_content",
        item.id,
        {"content_hash": item.content_hash, "url": item.published_url},
    )
    await session.commit()
    return (await _content_out(session, [item]))[0]


async def cancel(
    session: AsyncSession, *, org: "OrgContext", content_id: uuid.UUID, ctx: "RequestContext"
) -> ContentOut:
    item = await _get_content(session, content_id, lock=True)
    if item.status in (ContentStatus.PUBLISHED, ContentStatus.CANCELLED):
        raise ConflictError(f"This content is already {item.status.value}.")
    item.status = ContentStatus.CANCELLED
    item.scheduled_for = None
    _record(session, org, ctx, "marketing.content_cancelled", "marketing_content", item.id)
    await session.commit()
    return (await _content_out(session, [item]))[0]


async def delete_content(
    session: AsyncSession, *, org: "OrgContext", content_id: uuid.UUID, ctx: "RequestContext"
) -> None:
    item = await _get_content(session, content_id)
    if item.status == ContentStatus.PUBLISHED:
        raise ConflictError("Published content is kept as a record. Cancel or archive instead.")
    _record(
        session,
        org,
        ctx,
        "marketing.content_deleted",
        "marketing_content",
        item.id,
        {"title": item.title},
    )
    await session.delete(item)
    await session.commit()


# --- results ------------------------------------------------------------------------


async def add_result(
    session: AsyncSession,
    *,
    org: "OrgContext",
    content_id: uuid.UUID,
    data: ResultCreate,
    ctx: "RequestContext",
) -> ContentDetail:
    item = await _get_content(session, content_id)
    if item.status != ContentStatus.PUBLISHED:
        raise ConflictError("Results can be recorded for published content only.")
    if data.period_end < data.period_start:
        raise InvalidMarketingInputError("The period cannot end before it starts.")
    if item.published_at and data.period_end < item.published_at.date():
        raise InvalidMarketingInputError("The period ends before the content was published.")
    if data.period_end > _now().date() + timedelta(days=1):
        raise InvalidMarketingInputError("Results cannot be recorded for future dates.")
    if all(v is None for v in (data.impressions, data.clicks, data.conversions, data.spend_minor)):
        raise InvalidMarketingInputError("Enter at least one figure.")
    if data.impressions is not None and data.clicks is not None and data.clicks > data.impressions:
        raise InvalidMarketingInputError("Clicks cannot exceed impressions for the same period.")
    result = Result(
        organization_id=org.organization_id,
        content_id=item.id,
        created_by_id=org.principal.user_id,
        **data.model_dump(),
    )
    session.add(result)
    await session.flush()
    _record(
        session,
        org,
        ctx,
        "marketing.result_recorded",
        "marketing_result",
        result.id,
        {"content_id": str(item.id), "source": data.source},
    )
    await session.commit()
    return await get_content(session, item.id)


async def delete_result(
    session: AsyncSession, *, org: "OrgContext", result_id: uuid.UUID, ctx: "RequestContext"
) -> None:
    result = await session.scalar(select(Result).where(Result.id == result_id))
    if result is None:
        raise NotFoundError("Result not found.")
    _record(
        session,
        org,
        ctx,
        "marketing.result_deleted",
        "marketing_result",
        result.id,
        {"content_id": str(result.content_id)},
    )
    await session.delete(result)
    await session.commit()


# --- overview -----------------------------------------------------------------------


async def overview(session: AsyncSession) -> MarketingOverview:
    now = _now()
    campaigns = {
        status.value: int(count)
        for status, count in (
            await session.execute(select(Campaign.status, func.count()).group_by(Campaign.status))
        ).all()
    }
    content = {
        status.value: int(count)
        for status, count in (
            await session.execute(select(Content.status, func.count()).group_by(Content.status))
        ).all()
    }
    upcoming = await session.scalar(
        select(func.count())
        .select_from(Content)
        .where(
            Content.status == ContentStatus.SCHEDULED,
            Content.scheduled_for >= now,
            Content.scheduled_for < now + timedelta(days=7),
        )
    )
    recent = await session.scalar(
        select(func.count())
        .select_from(Content)
        .where(Content.published_at >= now - timedelta(days=30))
    )
    results = list((await session.scalars(select(Result))).all())
    return MarketingOverview(
        campaigns_by_status=campaigns,
        content_by_status=content,
        awaiting_review=content.get(ContentStatus.IN_REVIEW.value, 0),
        scheduled_next_7_days=int(upcoming or 0),
        published_last_30_days=int(recent or 0),
        results=totals(results),
    )
