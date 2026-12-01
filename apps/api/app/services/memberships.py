import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.organization import Membership, MembershipRole


async def find_membership_role(
    session: AsyncSession, organization_id: uuid.UUID, user_id: uuid.UUID
) -> MembershipRole | None:
    """Caller's role in an organization, or None. Under RLS, other tenants are invisible anyway."""
    return (
        await session.execute(
            select(Membership.role).where(
                Membership.organization_id == organization_id, Membership.user_id == user_id
            )
        )
    ).scalar_one_or_none()
