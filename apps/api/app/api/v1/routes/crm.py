"""CRM: contacts, deals, interactions and referrals (including BNI chapter referrals).

Organization: X-Organization-ID. Everyone in the organization reads; members and above
create and edit; admins and owners delete. Enforced here and by row-level security.
"""

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import OrgContext, OrgContextDep, OrgDbDep, RequestContextDep, require_role
from app.models.crm import ContactStage, DealStage, ReferralDirection, ReferralStatus
from app.models.organization import MembershipRole
from app.schemas.crm import (
    ContactCreate,
    ContactDetail,
    ContactOut,
    ContactPage,
    ContactUpdate,
    DealCreate,
    DealOut,
    DealUpdate,
    FollowUp,
    InteractionCreate,
    InteractionOut,
    PipelineSummary,
    ReferralCreate,
    ReferralOut,
    ReferralSummary,
    ReferralUpdate,
)
from app.schemas.errors import error_responses
from app.services import crm

router = APIRouter(prefix="/crm", tags=["crm"])

MemberDep = Annotated[OrgContext, Depends(require_role(MembershipRole.MEMBER))]
AdminDep = Annotated[OrgContext, Depends(require_role(MembershipRole.ADMIN))]
READ = error_responses(401, 404)
WRITE = error_responses(401, 403, 404, 409, 422)


def _no_content() -> Response:
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- contacts -------------------------------------------------------------


@router.get("/contacts", response_model=ContactPage, responses=READ)
async def list_contacts(
    _org: OrgContextDep,
    session: OrgDbDep,
    q: Annotated[str | None, Query(max_length=100)] = None,
    stage: ContactStage | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ContactPage:
    return await crm.list_contacts(session, q=q, stage=stage, limit=limit, offset=offset)


@router.post(
    "/contacts", response_model=ContactOut, status_code=status.HTTP_201_CREATED, responses=WRITE
)
async def create_contact(
    body: ContactCreate, org: MemberDep, session: OrgDbDep, ctx: RequestContextDep
) -> ContactOut:
    return await crm.create_contact(session, org=org, data=body, ctx=ctx)


@router.get(
    "/follow-ups",
    response_model=list[FollowUp],
    responses=READ,
    summary="Contacts with a follow-up due within N days (overdue first)",
)
async def list_follow_ups(
    _org: OrgContextDep,
    session: OrgDbDep,
    within_days: Annotated[int, Query(ge=0, le=90)] = 7,
) -> list[FollowUp]:
    return await crm.follow_ups(session, within_days=within_days)


@router.get("/contacts/{contact_id}", response_model=ContactDetail, responses=READ)
async def read_contact(
    contact_id: uuid.UUID, _org: OrgContextDep, session: OrgDbDep
) -> ContactDetail:
    return await crm.get_contact(session, contact_id)


@router.patch("/contacts/{contact_id}", response_model=ContactOut, responses=WRITE)
async def update_contact(
    contact_id: uuid.UUID,
    body: ContactUpdate,
    org: MemberDep,
    session: OrgDbDep,
    ctx: RequestContextDep,
) -> ContactOut:
    return await crm.update_contact(session, org=org, contact_id=contact_id, data=body, ctx=ctx)


@router.delete("/contacts/{contact_id}", status_code=status.HTTP_204_NO_CONTENT, responses=WRITE)
async def delete_contact(
    contact_id: uuid.UUID, org: AdminDep, session: OrgDbDep, ctx: RequestContextDep
) -> Response:
    await crm.delete_contact(session, org=org, contact_id=contact_id, ctx=ctx)
    return _no_content()


@router.post(
    "/contacts/{contact_id}/interactions",
    response_model=InteractionOut,
    status_code=status.HTTP_201_CREATED,
    responses=WRITE,
    summary="Log a call, meeting, email or note (append-only)",
)
async def log_interaction(
    contact_id: uuid.UUID,
    body: InteractionCreate,
    org: MemberDep,
    session: OrgDbDep,
    ctx: RequestContextDep,
) -> InteractionOut:
    return await crm.log_interaction(session, org=org, contact_id=contact_id, data=body, ctx=ctx)


# --- deals ----------------------------------------------------------------


@router.get("/deals", response_model=list[DealOut], responses=READ)
async def list_deals(
    _org: OrgContextDep,
    session: OrgDbDep,
    stage: DealStage | None = None,
    contact_id: uuid.UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 200,
) -> list[DealOut]:
    return await crm.list_deals(session, stage=stage, contact_id=contact_id, limit=limit)


@router.post("/deals", response_model=DealOut, status_code=status.HTTP_201_CREATED, responses=WRITE)
async def create_deal(
    body: DealCreate, org: MemberDep, session: OrgDbDep, ctx: RequestContextDep
) -> DealOut:
    return await crm.create_deal(session, org=org, data=body, ctx=ctx)


@router.get(
    "/pipeline",
    response_model=PipelineSummary,
    responses=READ,
    summary="Deal counts and exact totals per stage and currency",
)
async def read_pipeline(_org: OrgContextDep, session: OrgDbDep) -> PipelineSummary:
    return await crm.pipeline_summary(session)


@router.patch("/deals/{deal_id}", response_model=DealOut, responses=WRITE)
async def update_deal(
    deal_id: uuid.UUID, body: DealUpdate, org: MemberDep, session: OrgDbDep, ctx: RequestContextDep
) -> DealOut:
    return await crm.update_deal(session, org=org, deal_id=deal_id, data=body, ctx=ctx)


@router.delete("/deals/{deal_id}", status_code=status.HTTP_204_NO_CONTENT, responses=WRITE)
async def delete_deal(
    deal_id: uuid.UUID, org: AdminDep, session: OrgDbDep, ctx: RequestContextDep
) -> Response:
    await crm.delete_deal(session, org=org, deal_id=deal_id, ctx=ctx)
    return _no_content()


# --- referrals ------------------------------------------------------------


@router.get("/referrals", response_model=list[ReferralOut], responses=READ)
async def list_referrals(
    _org: OrgContextDep,
    session: OrgDbDep,
    direction: ReferralDirection | None = None,
    status_filter: Annotated[ReferralStatus | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 200,
) -> list[ReferralOut]:
    return await crm.list_referrals(session, direction=direction, status=status_filter, limit=limit)


@router.post(
    "/referrals", response_model=ReferralOut, status_code=status.HTTP_201_CREATED, responses=WRITE
)
async def create_referral(
    body: ReferralCreate, org: MemberDep, session: OrgDbDep, ctx: RequestContextDep
) -> ReferralOut:
    return await crm.create_referral(session, org=org, data=body, ctx=ctx)


@router.get(
    "/referrals/summary",
    response_model=ReferralSummary,
    responses=READ,
    summary="Referral counts, conversions and closed business from recorded referrals",
)
async def read_referral_summary(
    _org: OrgContextDep, session: OrgDbDep, since: date | None = None
) -> ReferralSummary:
    return await crm.referral_summary(session, since=since)


@router.patch("/referrals/{referral_id}", response_model=ReferralOut, responses=WRITE)
async def update_referral(
    referral_id: uuid.UUID,
    body: ReferralUpdate,
    org: MemberDep,
    session: OrgDbDep,
    ctx: RequestContextDep,
) -> ReferralOut:
    return await crm.update_referral(session, org=org, referral_id=referral_id, data=body, ctx=ctx)


@router.delete("/referrals/{referral_id}", status_code=status.HTTP_204_NO_CONTENT, responses=WRITE)
async def delete_referral(
    referral_id: uuid.UUID, org: AdminDep, session: OrgDbDep, ctx: RequestContextDep
) -> Response:
    await crm.delete_referral(session, org=org, referral_id=referral_id, ctx=ctx)
    return _no_content()
