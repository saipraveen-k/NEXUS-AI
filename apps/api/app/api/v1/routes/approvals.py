"""Approval inbox. Members can see requests; only admins and owners can decide them."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import (
    OrgContext,
    OrgContextDep,
    OrgDbDep,
    RequestContextDep,
    SettingsDep,
    require_role,
)
from app.models.organization import MembershipRole
from app.schemas.approvals import ApprovalCounts, ApprovalOut, ApproveRequest, RejectRequest
from app.schemas.errors import error_responses
from app.services import approvals as approval_service

router = APIRouter(prefix="/approvals", tags=["approvals"])
AdminDep = Annotated[OrgContext, Depends(require_role(MembershipRole.ADMIN))]


@router.get("", response_model=list[ApprovalOut], responses=error_responses(401, 404))
async def list_approvals(
    _org: OrgContextDep,
    session: OrgDbDep,
    status: Annotated[str, Query(pattern="^(pending|all)$")] = "pending",
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[ApprovalOut]:
    return await approval_service.list_approvals(
        session, pending_only=status == "pending", limit=limit
    )


@router.get("/counts", response_model=ApprovalCounts, responses=error_responses(401, 404))
async def approval_counts(_org: OrgContextDep, session: OrgDbDep) -> ApprovalCounts:
    return ApprovalCounts(pending=await approval_service.count_pending(session))


@router.get("/{approval_id}", response_model=ApprovalOut, responses=error_responses(401, 404))
async def read_approval(
    approval_id: uuid.UUID, _org: OrgContextDep, session: OrgDbDep
) -> ApprovalOut:
    return await approval_service.get_approval(session, approval_id)


@router.post(
    "/{approval_id}/approve",
    response_model=ApprovalOut,
    responses=error_responses(401, 403, 404, 409, 422),
    summary="Approve the exact reviewed payload and execute it once",
    description=(
        "Send the `payload_hash` of the request you reviewed. If the payload changed, the "
        "request expired, or it was already decided, nothing is executed (409)."
    ),
)
async def approve(
    approval_id: uuid.UUID,
    body: ApproveRequest,
    org: AdminDep,
    session: OrgDbDep,
    settings: SettingsDep,
    ctx: RequestContextDep,
) -> ApprovalOut:
    return await approval_service.approve_and_execute(
        session,
        approval_id=approval_id,
        org=org,
        reviewed_hash=body.payload_hash,
        note=body.note,
        settings=settings,
        ctx=ctx,
    )


@router.post(
    "/{approval_id}/reject",
    response_model=ApprovalOut,
    responses=error_responses(401, 403, 404, 409),
)
async def reject(
    approval_id: uuid.UUID,
    body: RejectRequest,
    org: AdminDep,
    session: OrgDbDep,
    ctx: RequestContextDep,
) -> ApprovalOut:
    return await approval_service.reject(
        session, approval_id=approval_id, org=org, note=body.note, ctx=ctx
    )
