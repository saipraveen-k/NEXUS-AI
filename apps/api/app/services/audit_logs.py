"""Reading the audit trail with keyset pagination (stable under concurrent inserts)."""

import base64
import binascii
import csv
import io
import json
import uuid
from datetime import datetime
from typing import Any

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
        query = query.where(_action_prefix_filter(action_prefix))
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


EXPORT_MAX_ROWS = 50_000
EXPORT_COLUMNS = (
    "created_at",
    "action",
    "actor_email",
    "actor_name",
    "resource_type",
    "resource_id",
    "ip_address",
    "request_id",
    "metadata",
)
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def _action_prefix_filter(prefix: str) -> Any:
    escaped = prefix.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return AuditLog.action.like(f"{escaped}%", escape="\\")


def _csv_cell(value: object) -> str:
    """Spreadsheet-safe text: a leading formula character is neutralised with a quote."""
    text = "" if value is None else str(value)
    return f"'{text}" if text.startswith(_FORMULA_PREFIXES) else text


async def export_audit_logs(
    session: AsyncSession,
    *,
    organization_id: uuid.UUID,
    since: datetime | None,
    until: datetime | None,
    action_prefix: str | None,
) -> tuple[str, int, bool]:
    """CSV of the organization's audit trail, oldest first. Returns (csv, rows, truncated)."""
    query = (
        select(AuditLog, User)
        .outerjoin(User, User.id == AuditLog.actor_user_id)
        .where(AuditLog.organization_id == organization_id)
        .order_by(AuditLog.created_at.asc(), AuditLog.id.asc())
        .limit(EXPORT_MAX_ROWS + 1)
    )
    if since is not None:
        query = query.where(AuditLog.created_at >= since)
    if until is not None:
        query = query.where(AuditLog.created_at < until)
    if action_prefix:
        query = query.where(_action_prefix_filter(action_prefix))
    rows = (await session.execute(query)).all()
    truncated = len(rows) > EXPORT_MAX_ROWS
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(EXPORT_COLUMNS)
    for entry, user in rows[:EXPORT_MAX_ROWS]:
        writer.writerow(
            [
                entry.created_at.isoformat(),
                _csv_cell(entry.action),
                _csv_cell(user.email if user else ""),
                _csv_cell(user.full_name if user else ""),
                _csv_cell(entry.resource_type),
                _csv_cell(entry.resource_id),
                _csv_cell(entry.ip_address),
                _csv_cell(entry.request_id),
                _csv_cell(json.dumps(entry.details, sort_keys=True, default=str)),
            ]
        )
    return buffer.getvalue(), min(len(rows), EXPORT_MAX_ROWS), truncated
