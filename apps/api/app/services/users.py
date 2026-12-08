import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import UnauthorizedError
from app.models.organization import Membership, Organization
from app.models.user import User
from app.schemas.users import MembershipOut, OrganizationSummary, UserMe


async def get_me(session: AsyncSession, user_id: uuid.UUID) -> UserMe:
    """Current user with memberships. ``session`` must be a tenant session for ``user_id``."""
    user = await session.scalar(select(User).where(User.id == user_id))
    if user is None:
        raise UnauthorizedError("Your session is invalid or has expired.")
    rows = (
        await session.execute(
            select(Membership.role, Organization)
            .join(Organization, Organization.id == Membership.organization_id)
            .where(Membership.user_id == user_id)
            .order_by(Organization.name)
        )
    ).all()
    return UserMe(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        email_verified=user.email_verified_at is not None,
        mfa_enabled=user.mfa_enabled_at is not None,
        created_at=user.created_at,
        memberships=[
            MembershipOut(
                organization=OrganizationSummary(
                    id=org.id,
                    name=org.name,
                    slug=org.slug,
                    require_two_factor=bool((org.settings or {}).get("require_two_factor")),
                ),
                role=role,
            )
            for role, org in rows
        ],
    )
