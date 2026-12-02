"""Organization invitations.

Accepting an invitation is the one place a user joins an organization they are
not yet a member of; it runs on the system path after verifying the token and
that the signed-in user's email matches the invited address.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-02
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

APP_ROLE = "nexus_app"
ADMIN = (
    "organization_id IN (SELECT app_user_org_ids()) "
    "AND app_has_org_role(organization_id, 'admin')"
)


def upgrade() -> None:
    role = postgresql.ENUM(name="membership_role", create_type=False)
    op.create_table(
        "invitations",
        sa.Column("id", sa.Uuid(), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column(
            "organization_id",
            sa.Uuid(),
            sa.ForeignKey(
                "organizations.id", ondelete="CASCADE", name="fk_invitations_organization_id_organizations"
            ),
            nullable=False,
        ),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("role", role, nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column(
            "invited_by_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="SET NULL", name="fk_invitations_invited_by_id_users"),
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True)),
        sa.Column(
            "accepted_by_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="SET NULL", name="fk_invitations_accepted_by_id_users"),
        ),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("token_hash", name="uq_invitations_token_hash"),
        sa.CheckConstraint("email = lower(email)", name="ck_invitations_email_lowercase"),
        sa.CheckConstraint("role <> 'owner'", name="ck_invitations_not_owner"),
    )
    op.create_index("ix_invitations_organization_id", "invitations", ["organization_id"])
    op.execute(f"GRANT SELECT, INSERT, UPDATE ON invitations TO {APP_ROLE}")
    op.execute("ALTER TABLE invitations ENABLE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY invitations_select ON invitations FOR SELECT TO {APP_ROLE} USING ({ADMIN})")
    op.execute(f"CREATE POLICY invitations_insert ON invitations FOR INSERT TO {APP_ROLE} WITH CHECK ({ADMIN})")
    op.execute(
        f"CREATE POLICY invitations_update ON invitations FOR UPDATE TO {APP_ROLE} "
        f"USING ({ADMIN}) WITH CHECK ({ADMIN})"
    )


def downgrade() -> None:
    op.drop_table("invitations")
