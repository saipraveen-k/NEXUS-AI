"""Audit trail. Entries are added to the caller's transaction so they commit or
roll back together with the action they describe."""

import uuid
from typing import TYPE_CHECKING, Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_log import AuditLog

if TYPE_CHECKING:
    from app.api.deps import RequestContext


def record(
    session: AsyncSession,
    *,
    action: str,
    ctx: "RequestContext",
    actor_user_id: uuid.UUID | None,
    organization_id: uuid.UUID | None = None,
    resource_type: str | None = None,
    resource_id: uuid.UUID | str | None = None,
    details: dict[str, Any] | None = None,
) -> AuditLog:
    entry = AuditLog(
        action=action,
        actor_user_id=actor_user_id,
        organization_id=organization_id,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        details=details or {},
        ip_address=ctx.ip_address,
        user_agent=ctx.user_agent,
        request_id=ctx.request_id,
    )
    session.add(entry)
    return entry
