from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from app.api.deps import OrgContext, OrgDbDep, RequestContextDep, require_role
from app.models.organization import MembershipRole
from app.schemas.audit import AuditLogPage
from app.schemas.errors import error_responses
from app.services import audit
from app.services.audit_logs import export_audit_logs, list_audit_logs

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


@router.get(
    "/export",
    response_class=Response,
    responses={
        200: {"content": {"text/csv": {}}, "description": "CSV, oldest first"},
        **error_responses(401, 403, 404, 422),
    },
    summary="Download the audit trail as CSV (admin or owner)",
    description=(
        "Up to 50,000 rows, oldest first, optionally limited by time (`since` inclusive, "
        "`until` exclusive) and action prefix. The `X-Export-Truncated` header says whether "
        "rows were left out. The export itself is recorded in the audit trail."
    ),
)
async def export_audit_log_csv(
    ctx: AdminDep,
    session: OrgDbDep,
    request_ctx: RequestContextDep,
    since: datetime | None = None,
    until: datetime | None = None,
    action: Annotated[str | None, Query(max_length=100)] = None,
) -> Response:
    body, rows, truncated = await export_audit_logs(
        session,
        organization_id=ctx.organization_id,
        since=since,
        until=until,
        action_prefix=action,
    )
    audit.record(
        session,
        action="audit.exported",
        ctx=request_ctx,
        actor_user_id=ctx.principal.user_id,
        organization_id=ctx.organization_id,
        details={
            "rows": rows,
            "truncated": truncated,
            "since": since.isoformat() if since else None,
            "until": until.isoformat() if until else None,
            "action": action,
        },
    )
    await session.commit()
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    return Response(
        content=body,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="audit-log-{stamp}.csv"',
            "Cache-Control": "no-store",
            "X-Export-Truncated": "true" if truncated else "false",
        },
    )
