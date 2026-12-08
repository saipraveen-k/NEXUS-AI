"""Scheduled HubSpot and QuickBooks imports.

One schedule per organization and provider. The worker runs a due import as the admin who
set the schedule (``run_as_id``), re-checking that they are still an admin first. Imports
only add and fill records, so repeated runs are safe.

Revision ID: 0020
Revises: 0019
Create Date: 2026-12-16
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0020"
down_revision: str | None = "0019"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

APP_ROLE = "nexus_app"
TENANT = "organization_id = app_current_org_id() AND organization_id IN (SELECT app_user_org_ids())"
ADMIN = f"{TENANT} AND app_has_org_role(organization_id, 'admin')"
TABLE = "integration_sync_schedules"


def upgrade() -> None:
    op.create_table(
        TABLE,
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("provider", sa.String(40), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("interval_hours", sa.Integer(), nullable=False),
        sa.Column("lookback_days", sa.Integer(), nullable=False, server_default="7"),
        sa.Column("next_run_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_run_at", sa.DateTime(timezone=True)),
        sa.Column("last_error", sa.String(500)),
        sa.Column(
            "run_as_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")
        ),
        sa.UniqueConstraint(
            "organization_id", "provider", name=op.f("uq_integration_sync_schedules_provider")
        ),
        sa.CheckConstraint(
            "provider IN ('hubspot', 'quickbooks')", name=op.f("ck_integration_sync_schedules_provider")
        ),
        sa.CheckConstraint(
            "interval_hours BETWEEN 6 AND 168", name=op.f("ck_integration_sync_schedules_interval")
        ),
        sa.CheckConstraint(
            "lookback_days BETWEEN 1 AND 90", name=op.f("ck_integration_sync_schedules_lookback")
        ),
    )
    op.create_index(
        op.f("ix_integration_sync_schedules_due"), TABLE, ["next_run_at"],
        postgresql_where=sa.text("enabled"),
    )
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {TABLE} TO {APP_ROLE}")
    op.execute(f"ALTER TABLE {TABLE} ENABLE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY {TABLE}_select ON {TABLE} FOR SELECT TO {APP_ROLE} USING ({TENANT})")
    op.execute(
        f"CREATE POLICY {TABLE}_insert ON {TABLE} FOR INSERT TO {APP_ROLE} WITH CHECK ({ADMIN})"
    )
    op.execute(
        f"CREATE POLICY {TABLE}_update ON {TABLE} FOR UPDATE TO {APP_ROLE} "
        f"USING ({ADMIN}) WITH CHECK ({ADMIN})"
    )
    op.execute(f"CREATE POLICY {TABLE}_delete ON {TABLE} FOR DELETE TO {APP_ROLE} USING ({ADMIN})")


def downgrade() -> None:
    op.drop_table(TABLE)
