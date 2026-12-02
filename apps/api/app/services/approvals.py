"""Approval gateway.

Lifecycle: pending → (approved →) executing → executed | failed
                   → rejected
                   → expired

Guarantees enforced here and in the database:
1. The payload is immutable (column grants), and its SHA-256 over canonical
   JSON is stored when the request is created.
2. To approve, the reviewer submits the hash of the payload they reviewed. The
   server recomputes the hash from the stored payload; all three must match.
3. Expired requests can never be approved.
4. A single conditional UPDATE (status = 'pending' → 'executing') claims the
   request, so concurrent or repeated approvals execute the action at most once.
5. Execution passes the approval id as the idempotency key to the tool.
6. Every decision and its outcome is written to the audit log.
"""

import hashlib
import json
import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppError, ConflictError, NotFoundError
from app.models.governance import Approval, ApprovalStatus
from app.models.user import User
from app.schemas.approvals import ApprovalOut
from app.services import audit

if TYPE_CHECKING:
    from app.api.deps import OrgContext, RequestContext


class PayloadMismatchError(AppError):
    status_code = 409
    code = "payload_mismatch"


class ApprovalExpiredError(AppError):
    status_code = 409
    code = "approval_expired"


def payload_hash(tool_name: str, payload: dict[str, Any]) -> str:
    canonical = json.dumps(
        {"tool": tool_name, "payload": payload},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _effective_status(approval: Approval, now: datetime) -> ApprovalStatus:
    if approval.status == ApprovalStatus.PENDING and approval.expires_at <= now:
        return ApprovalStatus.EXPIRED
    return approval.status


async def _to_out(session: AsyncSession, approvals: list[Approval]) -> list[ApprovalOut]:
    user_ids = {
        uid
        for a in approvals
        for uid in (a.requested_by_user_id, a.decided_by_id)
        if uid is not None
    }
    names = (
        {
            row[0]: row[1]
            for row in (
                await session.execute(select(User.id, User.full_name).where(User.id.in_(user_ids)))
            ).all()
        }
        if user_ids
        else {}
    )
    now = datetime.now(UTC)
    return [
        ApprovalOut(
            id=a.id,
            task_id=a.task_id,
            run_id=a.run_id,
            agent_id=a.agent_id,
            agent_name=a.agent_name,
            requested_by=names.get(a.requested_by_user_id) if a.requested_by_user_id else None,
            tool_name=a.tool_name,
            level=a.level,
            risk=a.risk,
            title=a.title,
            context=a.context,
            payload=a.payload,
            payload_hash=a.payload_hash,
            status=_effective_status(a, now),
            expires_at=a.expires_at,
            decided_by=names.get(a.decided_by_id) if a.decided_by_id else None,
            decided_at=a.decided_at,
            decision_note=a.decision_note,
            executed_at=a.executed_at,
            execution_result=a.execution_result,
            execution_error=a.execution_error,
            created_at=a.created_at,
        )
        for a in approvals
    ]


async def list_approvals(
    session: AsyncSession, *, pending_only: bool, limit: int
) -> list[ApprovalOut]:
    query = select(Approval).order_by(Approval.created_at.desc()).limit(limit)
    if pending_only:
        query = query.where(
            Approval.status == ApprovalStatus.PENDING, Approval.expires_at > datetime.now(UTC)
        )
    return await _to_out(session, list((await session.scalars(query)).all()))


async def count_pending(session: AsyncSession) -> int:
    from sqlalchemy import func

    return int(
        await session.scalar(
            select(func.count())
            .select_from(Approval)
            .where(
                Approval.status == ApprovalStatus.PENDING, Approval.expires_at > datetime.now(UTC)
            )
        )
        or 0
    )


async def get_approval(session: AsyncSession, approval_id: uuid.UUID) -> ApprovalOut:
    approval = await session.scalar(select(Approval).where(Approval.id == approval_id))
    if approval is None:
        raise NotFoundError("Approval request not found.")
    return (await _to_out(session, [approval]))[0]


async def _load_pending(session: AsyncSession, approval_id: uuid.UUID) -> Approval:
    approval = await session.scalar(select(Approval).where(Approval.id == approval_id))
    if approval is None:
        raise NotFoundError("Approval request not found.")
    now = datetime.now(UTC)
    status = _effective_status(approval, now)
    if status == ApprovalStatus.EXPIRED:
        if approval.status == ApprovalStatus.PENDING:
            approval.status = ApprovalStatus.EXPIRED
            await session.commit()
        raise ApprovalExpiredError("This request expired and can no longer be approved.")
    if status != ApprovalStatus.PENDING:
        raise ConflictError(f"This request was already {status.value}.")
    return approval


async def reject(
    session: AsyncSession,
    *,
    approval_id: uuid.UUID,
    org: "OrgContext",
    note: str | None,
    ctx: "RequestContext",
) -> ApprovalOut:
    await _load_pending(session, approval_id)
    now = datetime.now(UTC)
    result = await session.execute(
        update(Approval)
        .where(Approval.id == approval_id, Approval.status == ApprovalStatus.PENDING)
        .values(
            status=ApprovalStatus.REJECTED,
            decided_by_id=org.principal.user_id,
            decided_at=now,
            decision_note=note,
            updated_at=now,
        )
        .returning(Approval.id)
    )
    if result.scalar_one_or_none() is None:
        raise ConflictError("This request was decided by someone else just now.")
    audit.record(
        session,
        action="approval.rejected",
        ctx=ctx,
        actor_user_id=org.principal.user_id,
        organization_id=org.organization_id,
        resource_type="approval",
        resource_id=approval_id,
        details={"note": note},
    )
    await session.commit()
    return await get_approval(session, approval_id)


async def approve_and_execute(
    session: AsyncSession,
    *,
    approval_id: uuid.UUID,
    org: "OrgContext",
    reviewed_hash: str,
    note: str | None,
    settings: Settings,
    ctx: "RequestContext",
) -> ApprovalOut:
    from app.tools.builtin import TOOLS
    from app.tools.registry import ToolContext

    approval = await _load_pending(session, approval_id)

    # Integrity: the stored hash must match the stored payload, and the reviewer must have
    # seen exactly this payload.
    recomputed = payload_hash(approval.tool_name, approval.payload)
    if recomputed != approval.payload_hash:
        raise PayloadMismatchError("The stored payload failed its integrity check.")
    if reviewed_hash != approval.payload_hash:
        raise PayloadMismatchError(
            "The payload changed since you reviewed it. "
            "Review the current version and approve again."
        )
    tool = TOOLS.get(approval.tool_name)
    if tool is None or tool.handler is None or tool.input_model is None:
        raise ConflictError("The tool for this request is no longer available.")

    now = datetime.now(UTC)
    claimed = await session.execute(
        update(Approval)
        .where(
            Approval.id == approval_id,
            Approval.status == ApprovalStatus.PENDING,
            Approval.expires_at > now,
            Approval.payload_hash == reviewed_hash,
        )
        .values(
            status=ApprovalStatus.EXECUTING,
            decided_by_id=org.principal.user_id,
            decided_at=now,
            decision_note=note,
            updated_at=now,
        )
        .returning(Approval.id)
    )
    if claimed.scalar_one_or_none() is None:
        raise ConflictError("This request was decided by someone else just now.")
    audit.record(
        session,
        action="approval.approved",
        ctx=ctx,
        actor_user_id=org.principal.user_id,
        organization_id=org.organization_id,
        resource_type="approval",
        resource_id=approval_id,
        details={"tool": approval.tool_name, "payload_hash": approval.payload_hash, "note": note},
    )
    await session.commit()

    tool_context = ToolContext(
        session=session,
        organization_id=org.organization_id,
        user_id=org.principal.user_id,
        settings=settings,
        idempotency_key=str(approval_id),
        task_id=approval.task_id,
        agent_name=approval.agent_name,
    )
    try:
        args = tool.input_model.model_validate(approval.payload)
        output = await tool.handler(tool_context, args)
        status, result, error = ApprovalStatus.EXECUTED, output, None
    except Exception as exc:
        message = getattr(exc, "message", None) or str(exc) or type(exc).__name__
        status, result, error = ApprovalStatus.FAILED, None, message[:500]

    finished = datetime.now(UTC)
    await session.execute(
        update(Approval)
        .where(Approval.id == approval_id)
        .values(
            status=status,
            executed_at=finished,
            execution_result=result,
            execution_error=error,
            updated_at=finished,
        )
    )
    audit.record(
        session,
        action="approval.executed"
        if status == ApprovalStatus.EXECUTED
        else "approval.execution_failed",
        ctx=ctx,
        actor_user_id=org.principal.user_id,
        organization_id=org.organization_id,
        resource_type="approval",
        resource_id=approval_id,
        details={"tool": approval.tool_name, "error": error},
    )
    await session.commit()
    return await get_approval(session, approval_id)
