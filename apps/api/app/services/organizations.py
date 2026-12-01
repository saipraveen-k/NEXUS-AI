"""Organization lifecycle. All functions expect a *tenant* session: RLS is the
final authority on what the caller can read or change."""

import re
import secrets
import unicodedata
import uuid
from typing import TYPE_CHECKING

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError
from app.models.organization import Membership, MembershipRole, Organization
from app.models.user import User
from app.schemas.organizations import (
    MemberOut,
    OrganizationCreate,
    OrganizationOut,
    OrganizationWithRole,
)
from app.services import audit

if TYPE_CHECKING:
    from app.api.deps import RequestContext

_SLUG_MAX = 48
_SLUG_ATTEMPTS = 4


def slugify(name: str) -> str:
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-")[:_SLUG_MAX].strip("-")
    return slug if len(slug) >= 3 else f"org-{slug}".strip("-") if slug else "org"


def _is_slug_conflict(exc: IntegrityError) -> bool:
    return "uq_organizations_slug" in str(exc.orig)


async def create_organization(
    session: AsyncSession, *, user_id: uuid.UUID, data: OrganizationCreate, ctx: "RequestContext"
) -> OrganizationWithRole:
    base_slug = data.slug or slugify(data.name)
    for attempt in range(_SLUG_ATTEMPTS):
        slug = base_slug if attempt == 0 else f"{base_slug[:_SLUG_MAX]}-{secrets.token_hex(3)}"
        org = Organization(name=data.name, slug=slug, created_by_id=user_id)
        try:
            async with session.begin_nested():
                session.add(org)
                await session.flush()
            break
        except IntegrityError as exc:
            if not _is_slug_conflict(exc):
                raise
            if data.slug is not None:
                raise ConflictError("That organization URL is already taken.") from exc
    else:  # pragma: no cover - astronomically unlikely
        raise ConflictError("Could not allocate an organization URL. Try another name.")

    session.add(Membership(organization_id=org.id, user_id=user_id, role=MembershipRole.OWNER))
    await session.flush()
    audit.record(
        session,
        action="organization.created",
        ctx=ctx,
        actor_user_id=user_id,
        organization_id=org.id,
        resource_type="organization",
        resource_id=org.id,
        details={"name": org.name, "slug": org.slug},
    )
    await session.commit()
    return OrganizationWithRole(
        **OrganizationOut.model_validate(org).model_dump(), role=MembershipRole.OWNER
    )


async def list_organizations(
    session: AsyncSession, user_id: uuid.UUID
) -> list[OrganizationWithRole]:
    rows = (
        await session.execute(
            select(Organization, Membership.role)
            .join(Membership, Membership.organization_id == Organization.id)
            .where(Membership.user_id == user_id)
            .order_by(Organization.name)
        )
    ).all()
    return [
        OrganizationWithRole(**OrganizationOut.model_validate(org).model_dump(), role=role)
        for org, role in rows
    ]


async def get_organization(session: AsyncSession, organization_id: uuid.UUID) -> Organization:
    org = await session.scalar(select(Organization).where(Organization.id == organization_id))
    if org is None:
        raise NotFoundError("Organization not found.")
    return org


async def rename_organization(
    session: AsyncSession,
    *,
    organization_id: uuid.UUID,
    name: str,
    user_id: uuid.UUID,
    ctx: "RequestContext",
) -> Organization:
    org = await get_organization(session, organization_id)
    previous = org.name
    if previous != name:
        org.name = name
        await session.flush()
        audit.record(
            session,
            action="organization.updated",
            ctx=ctx,
            actor_user_id=user_id,
            organization_id=org.id,
            resource_type="organization",
            resource_id=org.id,
            details={"changes": {"name": {"from": previous, "to": name}}},
        )
        await session.commit()
    return org


async def list_members(session: AsyncSession, organization_id: uuid.UUID) -> list[MemberOut]:
    rows = (
        await session.execute(
            select(Membership, User)
            .join(User, User.id == Membership.user_id)
            .where(Membership.organization_id == organization_id)
            .order_by(User.full_name, User.email)
        )
    ).all()
    return [
        MemberOut(
            user_id=user.id,
            email=user.email,
            full_name=user.full_name,
            role=membership.role,
            joined_at=membership.created_at,
        )
        for membership, user in rows
    ]
