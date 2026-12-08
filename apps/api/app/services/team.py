"""Team management: invitations, role changes, removal.

Invariants:
* Only admins and owners manage members (RLS + checks here).
* Only owners can grant or revoke the owner role.
* An organization always keeps at least one owner (checked under a row lock).
* Invitations are single use, expire after 7 days, and can only be accepted by
  a signed-in user whose email matches the invited address.
"""

import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, ForbiddenError, NotFoundError
from app.core.security import hash_token
from app.models.invitation import Invitation
from app.models.organization import Membership, MembershipRole, Organization
from app.models.user import User
from app.schemas.team import InvitationCreated, InvitationOut, InvitationPreview
from app.services import audit, plans

if TYPE_CHECKING:
    from app.api.deps import OrgContext, Principal, RequestContext

INVITE_TTL = timedelta(days=7)


def _invitation_out(inv: Invitation, invited_by: str | None) -> InvitationOut:
    now = datetime.now(UTC)
    status = (
        "accepted"
        if inv.accepted_at
        else "revoked"
        if inv.revoked_at
        else "expired"
        if inv.expires_at <= now
        else "pending"
    )
    return InvitationOut(
        id=inv.id,
        email=inv.email,
        role=inv.role,
        status=status,
        invited_by=invited_by,
        expires_at=inv.expires_at,
        created_at=inv.created_at,
    )


async def create_invitation(
    session: AsyncSession,
    *,
    org: "OrgContext",
    email: str,
    role: MembershipRole,
    web_url: str,
    ctx: "RequestContext",
) -> InvitationCreated:
    if role == MembershipRole.OWNER:
        raise ForbiddenError("Ownership cannot be granted by invitation; promote a member instead.")
    if role == MembershipRole.ADMIN and not org.role.at_least(MembershipRole.ADMIN):
        raise ForbiddenError("Only admins and owners can invite admins.")
    existing_member = await session.scalar(
        select(Membership.id)
        .join(User, User.id == Membership.user_id)
        .where(Membership.organization_id == org.organization_id, User.email == email)
    )
    if existing_member is not None:
        raise ConflictError("This person is already a member.")
    await plans.require_room(session, org.organization_id, "members")

    token = secrets.token_urlsafe(32)
    invitation = Invitation(
        organization_id=org.organization_id,
        email=email,
        role=role,
        token_hash=hash_token(token),
        invited_by_id=org.principal.user_id,
        expires_at=datetime.now(UTC) + INVITE_TTL,
    )
    session.add(invitation)
    await session.flush()
    audit.record(
        session,
        action="member.invited",
        ctx=ctx,
        actor_user_id=org.principal.user_id,
        organization_id=org.organization_id,
        resource_type="invitation",
        resource_id=invitation.id,
        details={"email": email, "role": role.value},
    )
    await session.commit()
    inviter = await session.scalar(select(User.full_name).where(User.id == org.principal.user_id))
    base = _invitation_out(invitation, inviter)
    return InvitationCreated(
        **base.model_dump(), invite_url=f"{web_url.rstrip('/')}/invite/{token}"
    )


async def list_invitations(session: AsyncSession) -> list[InvitationOut]:
    rows = (
        await session.execute(
            select(Invitation, User.full_name)
            .outerjoin(User, User.id == Invitation.invited_by_id)
            .order_by(Invitation.created_at.desc())
            .limit(100)
        )
    ).all()
    return [_invitation_out(inv, name) for inv, name in rows]


async def revoke_invitation(
    session: AsyncSession, *, org: "OrgContext", invitation_id: uuid.UUID, ctx: "RequestContext"
) -> None:
    invitation = await session.scalar(select(Invitation).where(Invitation.id == invitation_id))
    if invitation is None:
        raise NotFoundError("Invitation not found.")
    if invitation.accepted_at is not None:
        raise ConflictError("This invitation was already accepted.")
    invitation.revoked_at = datetime.now(UTC)
    audit.record(
        session,
        action="member.invitation_revoked",
        ctx=ctx,
        actor_user_id=org.principal.user_id,
        organization_id=org.organization_id,
        resource_type="invitation",
        resource_id=invitation.id,
        details={"email": invitation.email},
    )
    await session.commit()


async def _usable_invitation(session: AsyncSession, token: str) -> Invitation:
    invitation = await session.scalar(
        select(Invitation).where(Invitation.token_hash == hash_token(token)).with_for_update()
    )
    if (
        invitation is None
        or invitation.revoked_at is not None
        or invitation.accepted_at is not None
        or invitation.expires_at <= datetime.now(UTC)
    ):
        raise NotFoundError("This invitation is invalid, expired or already used.")
    return invitation


async def preview_invitation(
    system: AsyncSession, *, token: str, principal: "Principal"
) -> InvitationPreview:
    invitation = await _usable_invitation(system, token)
    org_name = await system.scalar(
        select(Organization.name).where(Organization.id == invitation.organization_id)
    )
    return InvitationPreview(
        organization_name=org_name or "",
        role=invitation.role,
        email=invitation.email,
        email_matches=invitation.email == principal.email,
        expires_at=invitation.expires_at,
    )


async def accept_invitation(
    system: AsyncSession, *, token: str, principal: "Principal", ctx: "RequestContext"
) -> uuid.UUID:
    """System-path: the user is not a member yet, so RLS cannot authorize this insert."""
    invitation = await _usable_invitation(system, token)
    if invitation.email != principal.email:
        raise ForbiddenError(
            f"This invitation is for {invitation.email}. Sign in with that address to accept it."
        )
    already = await system.scalar(
        select(Membership.id).where(
            Membership.organization_id == invitation.organization_id,
            Membership.user_id == principal.user_id,
        )
    )
    now = datetime.now(UTC)
    if already is None:
        system.add(
            Membership(
                organization_id=invitation.organization_id,
                user_id=principal.user_id,
                role=invitation.role,
            )
        )
    invitation.accepted_at = now
    invitation.accepted_by_id = principal.user_id
    audit.record(
        system,
        action="member.joined",
        ctx=ctx,
        actor_user_id=principal.user_id,
        organization_id=invitation.organization_id,
        resource_type="invitation",
        resource_id=invitation.id,
        details={"email": invitation.email, "role": invitation.role.value},
    )
    await system.commit()
    return invitation.organization_id


async def _owner_count(session: AsyncSession, organization_id: uuid.UUID) -> int:
    rows = (
        await session.scalars(
            select(Membership.id)
            .where(
                Membership.organization_id == organization_id,
                Membership.role == MembershipRole.OWNER,
            )
            .with_for_update()
        )
    ).all()
    return len(rows)


async def _get_membership(
    session: AsyncSession, organization_id: uuid.UUID, user_id: uuid.UUID, *, lock: bool = True
) -> Membership:
    # FOR UPDATE is subject to the UPDATE policy (admins only), so callers that are
    # not admins (a member leaving) read without the lock.
    query = select(Membership).where(
        Membership.organization_id == organization_id, Membership.user_id == user_id
    )
    membership = await session.scalar(query.with_for_update() if lock else query)
    if membership is None:
        raise NotFoundError("Member not found.")
    return membership


async def change_role(
    session: AsyncSession,
    *,
    org: "OrgContext",
    user_id: uuid.UUID,
    role: MembershipRole,
    ctx: "RequestContext",
) -> None:
    if not org.role.at_least(MembershipRole.ADMIN):
        raise ForbiddenError("Only admins and owners can change roles.")
    membership = await _get_membership(session, org.organization_id, user_id)
    if (role == MembershipRole.OWNER or membership.role == MembershipRole.OWNER) and (
        org.role != MembershipRole.OWNER
    ):
        raise ForbiddenError("Only owners can grant or remove the owner role.")
    demoting_owner = membership.role == MembershipRole.OWNER and role != MembershipRole.OWNER
    if demoting_owner and await _owner_count(session, org.organization_id) <= 1:
        raise ConflictError("An organization must keep at least one owner.")
    previous = membership.role
    if previous == role:
        return
    membership.role = role
    audit.record(
        session,
        action="member.role_changed",
        ctx=ctx,
        actor_user_id=org.principal.user_id,
        organization_id=org.organization_id,
        resource_type="user",
        resource_id=user_id,
        details={"from": previous.value, "to": role.value},
    )
    await session.commit()


async def remove_member(
    session: AsyncSession, *, org: "OrgContext", user_id: uuid.UUID, ctx: "RequestContext"
) -> None:
    leaving_self = user_id == org.principal.user_id
    if not leaving_self and not org.role.at_least(MembershipRole.ADMIN):
        raise ForbiddenError("Only admins and owners can remove members.")
    membership = await _get_membership(
        session, org.organization_id, user_id, lock=org.role.at_least(MembershipRole.ADMIN)
    )
    if membership.role == MembershipRole.OWNER:
        if not leaving_self and org.role != MembershipRole.OWNER:
            raise ForbiddenError("Only owners can remove an owner.")
        if await _owner_count(session, org.organization_id) <= 1:
            raise ConflictError("An organization must keep at least one owner.")
    # Audit first: after deleting their own membership the actor can no longer write here.
    audit.record(
        session,
        action="member.left" if leaving_self else "member.removed",
        ctx=ctx,
        actor_user_id=org.principal.user_id,
        organization_id=org.organization_id,
        resource_type="user",
        resource_id=user_id,
        details={"role": membership.role.value},
    )
    await session.flush()
    await session.delete(membership)
    await session.commit()


async def member_count(session: AsyncSession, organization_id: uuid.UUID) -> int:
    return int(
        await session.scalar(
            select(func.count())
            .select_from(Membership)
            .where(Membership.organization_id == organization_id)
        )
        or 0
    )
