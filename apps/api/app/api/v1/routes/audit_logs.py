from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from app.api.deps import OrgContext, OrgDbDep, require_role
from app.models.organization import MembershipRole
from app.schemas.audit import AuditLogPage
from app.schemas.errors import error_responses
from app.services.audit_logs import list_audit_logs

router = APIRouter(prefix="/audit-logs", tags=["audit"])

AdminDep = Annotated[OrgContext, Depends(require_role(MembershipRole.ADMIN))]


@router.get(
    "",
    response_model=AuditLogPage,
    responses=error_responses(400, 401, 403, 404),
    summary="Audit trail of the selected organization (admin or owner)",
    description="Select the organization with the `X-Organization-ID` header. Newest first.",
)
async def read_audit_logs(
    ctx: AdminDep,
    session: OrgDbDep,
    response: Response,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    cursor: Annotated[str | None, Query(max_length=200)] = None,
    action: Annotated[str | None, Query(max_length=100, description="Action prefix filter")] = None,
) -> AuditLogPage:
    response.headers["Cache-Control"] = "no-store"
    return await list_audit_logs(
        session,
        organization_id=ctx.organization_id,
        limit=limit,
        cursor=cursor,
        action_prefix=action,
    )
