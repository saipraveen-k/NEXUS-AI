"""Marketing: campaigns, content review and calendar, and recorded results.

Organization: X-Organization-ID. Everyone reads. Members plan campaigns, write content,
submit it for review, schedule and record publication of approved content, and record
results. Admins approve content and delete. Enforced here and by row-level security.

NEXUS does not post to social networks or send email: "published" records what a person
published. Approvals are bound to the content hash the reviewer saw.
"""

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import OrgContext, OrgContextDep, OrgDbDep, RequestContextDep, require_role
from app.models.marketing import CampaignStatus, Channel, ContentStatus
from app.models.organization import MembershipRole
from app.schemas.errors import error_responses
from app.schemas.marketing import (
    CampaignCreate,
    CampaignOut,
    CampaignUpdate,
    ContentCreate,
    ContentDetail,
    ContentOut,
    ContentUpdate,
    MarketingOverview,
    PublishRecord,
    ResultCreate,
    ReviewDecision,
    ScheduleRequest,
)
from app.services import marketing

router = APIRouter(prefix="/marketing", tags=["marketing"])

MemberDep = Annotated[OrgContext, Depends(require_role(MembershipRole.MEMBER))]
AdminDep = Annotated[OrgContext, Depends(require_role(MembershipRole.ADMIN))]
READ = error_responses(401, 404, 422)
WRITE = error_responses(401, 403, 404, 409, 422)


@router.get("/overview", response_model=MarketingOverview, responses=READ)
async def read_overview(_org: OrgContextDep, session: OrgDbDep) -> MarketingOverview:
    return await marketing.overview(session)


# --- campaigns --------------------------------------------------------------------


@router.get("/campaigns", response_model=list[CampaignOut], responses=READ)
async def list_campaigns(
    _org: OrgContextDep,
    session: OrgDbDep,
    status_filter: Annotated[CampaignStatus | None, Query(alias="status")] = None,
) -> list[CampaignOut]:
    return await marketing.list_campaigns(session, status=status_filter)


@router.post(
    "/campaigns", response_model=CampaignOut, status_code=status.HTTP_201_CREATED, responses=WRITE
)
async def create_campaign(
    body: CampaignCreate, org: MemberDep, session: OrgDbDep, ctx: RequestContextDep
) -> CampaignOut:
    return await marketing.create_campaign(session, org=org, data=body, ctx=ctx)


@router.get("/campaigns/{campaign_id}", response_model=CampaignOut, responses=READ)
async def read_campaign(
    campaign_id: uuid.UUID, _org: OrgContextDep, session: OrgDbDep
) -> CampaignOut:
    return await marketing.get_campaign(session, campaign_id)


@router.patch("/campaigns/{campaign_id}", response_model=CampaignOut, responses=WRITE)
async def update_campaign(
    campaign_id: uuid.UUID,
    body: CampaignUpdate,
    org: MemberDep,
    session: OrgDbDep,
    ctx: RequestContextDep,
) -> CampaignOut:
    return await marketing.update_campaign(
        session, org=org, campaign_id=campaign_id, data=body, ctx=ctx
    )


@router.delete("/campaigns/{campaign_id}", status_code=status.HTTP_204_NO_CONTENT, responses=WRITE)
async def delete_campaign(
    campaign_id: uuid.UUID, org: AdminDep, session: OrgDbDep, ctx: RequestContextDep
) -> Response:
    await marketing.delete_campaign(session, org=org, campaign_id=campaign_id, ctx=ctx)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- content ------------------------------------------------------------------------


@router.get(
    "/content",
    response_model=list[ContentOut],
    responses=READ,
    summary="Content; start/end filter by publication time, else scheduled time",
)
async def list_content(
    _org: OrgContextDep,
    session: OrgDbDep,
    campaign_id: uuid.UUID | None = None,
    status_filter: Annotated[ContentStatus | None, Query(alias="status")] = None,
    channel: Channel | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 200,
) -> list[ContentOut]:
    return await marketing.list_content(
        session,
        campaign_id=campaign_id,
        status=status_filter,
        channel=channel.value if channel else None,
        start=start,
        end=end,
        q=q,
        limit=limit,
    )


@router.post(
    "/content", response_model=ContentOut, status_code=status.HTTP_201_CREATED, responses=WRITE
)
async def create_content(
    body: ContentCreate, org: MemberDep, session: OrgDbDep, ctx: RequestContextDep
) -> ContentOut:
    return await marketing.create_content(session, org=org, data=body, ctx=ctx)


@router.get("/content/{content_id}", response_model=ContentDetail, responses=READ)
async def read_content(
    content_id: uuid.UUID, _org: OrgContextDep, session: OrgDbDep
) -> ContentDetail:
    return await marketing.get_content(session, content_id)


@router.patch(
    "/content/{content_id}",
    response_model=ContentOut,
    responses=WRITE,
    summary="Edit content; changing approved content returns it to draft",
)
async def update_content(
    content_id: uuid.UUID,
    body: ContentUpdate,
    org: MemberDep,
    session: OrgDbDep,
    ctx: RequestContextDep,
) -> ContentOut:
    return await marketing.update_content(
        session, org=org, content_id=content_id, data=body, ctx=ctx
    )


@router.post("/content/{content_id}/submit", response_model=ContentOut, responses=WRITE)
async def submit_content(
    content_id: uuid.UUID, org: MemberDep, session: OrgDbDep, ctx: RequestContextDep
) -> ContentOut:
    return await marketing.submit_for_review(session, org=org, content_id=content_id, ctx=ctx)


@router.post(
    "/content/{content_id}/review",
    response_model=ContentOut,
    responses=WRITE,
    summary="Approve or send back content in review (admin); bound to the hash reviewed",
)
async def review_content(
    content_id: uuid.UUID,
    body: ReviewDecision,
    org: AdminDep,
    session: OrgDbDep,
    ctx: RequestContextDep,
) -> ContentOut:
    return await marketing.review(session, org=org, content_id=content_id, decision=body, ctx=ctx)


@router.post(
    "/content/{content_id}/schedule",
    response_model=ContentOut,
    responses=WRITE,
    summary="Put approved content on the calendar (null unschedules). Nothing is posted.",
)
async def schedule_content(
    content_id: uuid.UUID,
    body: ScheduleRequest,
    org: MemberDep,
    session: OrgDbDep,
    ctx: RequestContextDep,
) -> ContentOut:
    return await marketing.schedule(
        session, org=org, content_id=content_id, scheduled_for=body.scheduled_for, ctx=ctx
    )


@router.post(
    "/content/{content_id}/published",
    response_model=ContentOut,
    responses=WRITE,
    summary="Record that a person published the approved content",
)
async def record_published(
    content_id: uuid.UUID,
    body: PublishRecord,
    org: MemberDep,
    session: OrgDbDep,
    ctx: RequestContextDep,
) -> ContentOut:
    return await marketing.record_published(
        session, org=org, content_id=content_id, data=body, ctx=ctx
    )


@router.post("/content/{content_id}/cancel", response_model=ContentOut, responses=WRITE)
async def cancel_content(
    content_id: uuid.UUID, org: MemberDep, session: OrgDbDep, ctx: RequestContextDep
) -> ContentOut:
    return await marketing.cancel(session, org=org, content_id=content_id, ctx=ctx)


@router.delete("/content/{content_id}", status_code=status.HTTP_204_NO_CONTENT, responses=WRITE)
async def delete_content(
    content_id: uuid.UUID, org: AdminDep, session: OrgDbDep, ctx: RequestContextDep
) -> Response:
    await marketing.delete_content(session, org=org, content_id=content_id, ctx=ctx)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- results ------------------------------------------------------------------------


@router.post(
    "/content/{content_id}/results",
    response_model=ContentDetail,
    status_code=status.HTTP_201_CREATED,
    responses=WRITE,
    summary="Record results for published content, with their source",
)
async def add_result(
    content_id: uuid.UUID,
    body: ResultCreate,
    org: MemberDep,
    session: OrgDbDep,
    ctx: RequestContextDep,
) -> ContentDetail:
    return await marketing.add_result(session, org=org, content_id=content_id, data=body, ctx=ctx)


@router.delete("/results/{result_id}", status_code=status.HTTP_204_NO_CONTENT, responses=WRITE)
async def delete_result(
    result_id: uuid.UUID, org: AdminDep, session: OrgDbDep, ctx: RequestContextDep
) -> Response:
    await marketing.delete_result(session, org=org, result_id=result_id, ctx=ctx)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
