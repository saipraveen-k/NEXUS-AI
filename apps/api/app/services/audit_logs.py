"""Reading the audit trail with keyset pagination (stable under concurrent inserts)."""

import base64
import binascii
import uuid
from datetime import datetime

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.models.audit_log import AuditLog
from app.models.user import User
from app.schemas.audit import AuditActor, AuditLogOut, AuditLogPage


class InvalidCursorError(AppError):
    status_code = 400
    code = "invalid_cursor"


def encode_cursor(created_at: datetime, entry_id: uuid.UUID) -> str:
    raw = f"{created_at.isoformat()}|{entry_id}".encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode_cursor(cursor: str) -> tuple[datetime, uuid.UUID]:
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        created_at_raw, entry_id = base64.urlsafe_b64decode(padded).decode().split("|", 1)
        return datetime.fromisoformat(created_at_raw), uuid.UUID(entry_id)
    except (ValueError, binascii.Error, UnicodeDecodeError) as exc:
        raise InvalidCursorError("Invalid pagination cursor.") from exc


async def list_audit_logs(
    session: AsyncSession,
    *,
    organization_id: uuid.UUID,
    limit: int,
    cursor: str | None,
    action_prefix: str | None = None,
) -> AuditLogPage:
    query = (
        select(AuditLog, User)
        .outerjoin(User, User.id == AuditLog.actor_user_id)
        .where(AuditLog.organization_id == organization_id)
        .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .limit(limit + 1)
    )
    if action_prefix:
        escaped = action_prefix.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        query = query.where(AuditLog.action.like(f"{escaped}%", escape="\\"))
    if cursor:
        created_at, entry_id = decode_cursor(cursor)
        query = query.where(
            or_(
                AuditLog.created_at < created_at,
                and_(AuditLog.created_at == created_at, AuditLog.id < entry_id),
            )
        )

    rows = (await session.execute(query)).all()
    page = rows[:limit]
    items = [
        AuditLogOut(
            id=entry.id,
            action=entry.action,
            actor=AuditActor(id=user.id, email=user.email, full_name=user.full_name)
            if user is not None
            else None,
            resource_type=entry.resource_type,
            resource_id=entry.resource_id,
            metadata=entry.details,
            ip_address=entry.ip_address,
            request_id=entry.request_id,
            created_at=entry.created_at,
        )
        for entry, user in page
    ]
    next_cursor = (
        encode_cursor(page[-1][0].created_at, page[-1][0].id) if len(rows) > limit else None
    )
    return AuditLogPage(items=items, next_cursor=next_cursor)
