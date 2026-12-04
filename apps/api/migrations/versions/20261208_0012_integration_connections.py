"""Integrations: OAuth connections (Google Workspace, Slack).

Controls enforced by the database:

* One connection per provider per organization.
* Tokens are stored only encrypted (Fernet); the API never returns them.
* RLS: everyone in the organization sees that a connection exists; members may update it
  (token refresh during an agent run); only admins connect (insert) or disconnect (delete).
* The application role can't change ``provider``, ``organization_id`` or ``account_id``.

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-08
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

APP_ROLE = "nexus_app"
TENANT = "organization_id = app_current_org_id() AND organization_id IN (SELECT app_user_org_ids())"
MEMBER = f"{TENANT} AND app_has_org_role(organization_id, 'member')"
ADMIN = f"{TENANT} AND app_has_org_role(organization_id, 'admin')"
UPDATABLE = (
    "status, account_name, scopes, access_token_encrypted, refresh_token_encrypted, "
    "expires_at, last_error, connected_by_id, updated_at"
)


def upgrade() -> None:
    op.create_table(
        "integration_connections",
        sa.Column("id", sa.Uuid(), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column(
            "organization_id",
            sa.Uuid(),
            sa.ForeignKey(
                "organizations.id",
                ondelete="CASCADE",
                name="fk_integration_connections_organization_id_organizations",
            ),
            nullable=False,
        ),
        sa.Column("provider", sa.String(40), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("account_id", sa.String(200), nullable=False),
        sa.Column("account_name", sa.String(320), nullable=False),
        sa.Column("scopes", postgresql.ARRAY(sa.String(200)), nullable=False),
        sa.Column("access_token_encrypted", sa.Text(), nullable=False),
        sa.Column("refresh_token_encrypted", sa.Text()),
        sa.Column("expires_at", sa.DateTime(timezone=True)),
        sa.Column("last_error", sa.String(500)),
        sa.Column(
            "connected_by_id",
            sa.Uuid(),
            sa.ForeignKey(
                "users.id",
                ondelete="SET NULL",
                name="fk_integration_connections_connected_by_id_users",
            ),
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint(
            "organization_id", "provider", name="uq_integration_connections_provider"
        ),
        sa.CheckConstraint(
            "provider IN ('google_workspace', 'slack')", name="ck_integration_connections_provider"
        ),
        sa.CheckConstraint(
            "status IN ('active', 'error')", name="ck_integration_connections_status"
        ),
    )
    op.execute(f"GRANT SELECT, INSERT, DELETE ON integration_connections TO {APP_ROLE}")
    op.execute(f"GRANT UPDATE ({UPDATABLE}) ON integration_connections TO {APP_ROLE}")
    op.execute("ALTER TABLE integration_connections ENABLE ROW LEVEL SECURITY")
    for action, clause, rule in (
        ("select", "USING", TENANT),
        ("insert", "WITH CHECK", ADMIN),
        ("delete", "USING", ADMIN),
    ):
        op.execute(
            f"CREATE POLICY integration_connections_{action} ON integration_connections "
            f"FOR {action.upper()} TO {APP_ROLE} {clause} ({rule})"
        )
    op.execute(
        f"CREATE POLICY integration_connections_update ON integration_connections "
        f"FOR UPDATE TO {APP_ROLE} USING ({MEMBER}) WITH CHECK ({MEMBER})"
    )


def downgrade() -> None:
    op.drop_table("integration_connections")
