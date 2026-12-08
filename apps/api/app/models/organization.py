import enum
import uuid
from typing import Any

from sqlalchemy import Enum, ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.user import User


class MembershipRole(enum.StrEnum):
    """Built-in roles, most privileged first. Ranks must match ``app_role_rank`` in SQL."""

    OWNER = "owner"
    ADMIN = "admin"
    MEMBER = "member"
    VIEWER = "viewer"

    @property
    def rank(self) -> int:
        return {"owner": 4, "admin": 3, "member": 2, "viewer": 1}[self.value]

    def at_least(self, other: "MembershipRole") -> bool:
        return self.rank >= other.rank


membership_role_enum = Enum(
    MembershipRole,
    name="membership_role",
    values_callable=lambda roles: [r.value for r in roles],
    validate_strings=True,
)


class Organization(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A tenant. Every business record belongs to exactly one organization."""

    __tablename__ = "organizations"

    name: Mapped[str] = mapped_column(String(120))
    slug: Mapped[str] = mapped_column(String(63), unique=True)
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    # Organization policy, e.g. {"auto_execute_level_1": false, "approval_ttl_hours": 24}.
    settings: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    # free | team | business (see app.core.plans); changed only by an operator.
    plan: Mapped[str] = mapped_column(String(20), default="free", server_default="free")


class Membership(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "memberships"
    __table_args__ = (UniqueConstraint("organization_id", "user_id"),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE")
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[MembershipRole] = mapped_column(membership_role_enum)

    organization: Mapped[Organization] = relationship(lazy="raise")
    user: Mapped[User] = relationship(lazy="raise")
