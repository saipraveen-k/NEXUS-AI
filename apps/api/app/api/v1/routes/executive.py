"""Executive Intelligence: exact figures across modules, rule-based risks, AI briefings.

Organization: X-Organization-ID. Everyone in the organization reads. Members request
briefings (queued as a task for the Executive agent, so the model must be configured and the
task rate limit applies). Admins delete reports. Row-level security scopes every query.
"""

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.ai.anthropic_provider import NOT_CONFIGURED_MESSAGE
from app.ai.provider import ProviderNotConfiguredError
from app.api.deps import (
    OrgContext,
    OrgContextDep,
    OrgDbDep,
    RequestContextDep,
    SettingsDep,
    require_role,
)
from app.api.v1.routes.tasks import LimiterDep, ProviderDep, _enforce_task_rate
from app.models.organization import MembershipRole
from app.schemas.errors import error_responses
from app.schemas.executive import ExecutiveOverview, ReportCreate, ReportDetail, ReportOut
from app.services import executive

router = APIRouter(prefix="/executive", tags=["executive"])

MemberDep = Annotated[OrgContext, Depends(require_role(MembershipRole.MEMBER))]
AdminDep = Annotated[OrgContext, Depends(require_role(MembershipRole.ADMIN))]


@router.get(
    "/overview",
    response_model=ExecutiveOverview,
    responses=error_responses(401, 404, 422),
    summary="Exact figures from every module for a period, with rule-based risks",
    description="Defaults to month to date. `scopes` says which period each section covers.",
)
async def read_overview(
    _org: OrgContextDep,
    session: OrgDbDep,
    start: date | None = None,
    end: date | None = None,
) -> ExecutiveOverview:
    start, end = executive.resolve_period(start, end)
    return await executive.overview(session, start=start, end=end)


@router.post(
    "/reports",
    response_model=ReportDetail,
    status_code=status.HTTP_202_ACCEPTED,
    responses=error_responses(401, 403, 404, 409, 422, 429, 503),
    summary="Snapshot the figures and ask the Executive agent for a briefing",
)
async def create_report(
    body: ReportCreate,
    org: MemberDep,
    session: OrgDbDep,
    provider: ProviderDep,
    limiter: LimiterDep,
    settings: SettingsDep,
    ctx: RequestContextDep,
) -> ReportDetail:
    if not provider.configured:
        raise ProviderNotConfiguredError(NOT_CONFIGURED_MESSAGE)
    executive.resolve_period(body.start, body.end)  # reject a bad period before rate limiting
    await _enforce_task_rate(limiter, org, settings.tasks_per_hour)
    return await executive.create_report(session, org=org, data=body, ctx=ctx)


@router.get("/reports", response_model=list[ReportOut], responses=error_responses(401, 404))
async def list_reports(
    _org: OrgContextDep,
    session: OrgDbDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[ReportOut]:
    return await executive.list_reports(session, limit=limit)


@router.get(
    "/reports/{report_id}", response_model=ReportDetail, responses=error_responses(401, 404)
)
async def read_report(report_id: uuid.UUID, _org: OrgContextDep, session: OrgDbDep) -> ReportDetail:
    return await executive.get_report(session, report_id)


@router.delete(
    "/reports/{report_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses(401, 403, 404),
)
async def delete_report(
    report_id: uuid.UUID, org: AdminDep, session: OrgDbDep, ctx: RequestContextDep
) -> Response:
    await executive.delete_report(session, report_id, org=org, ctx=ctx)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
