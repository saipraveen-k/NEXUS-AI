"""Executive: saved briefings with the exact facts they were written from.

Controls enforced by the database:

* A report keeps a snapshot of the measured facts and its sha256. The application role has
  no UPDATE grant, so facts can't be changed after the report is created.
* The AI-written narrative is not stored here: it is the linked task's result, so it can only
  come from that recorded agent run.

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

APP_ROLE = "nexus_app"
TENANT = "organization_id = app_current_org_id() AND organization_id IN (SELECT app_user_org_ids())"
MEMBER = f"{TENANT} AND app_has_org_role(organization_id, 'member')"
ADMIN = f"{TENANT} AND app_has_org_role(organization_id, 'admin')"


def upgrade() -> None:
    op.create_table(
        "executive_reports",
        sa.Column("id", sa.Uuid(), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column(
            "organization_id",
            sa.Uuid(),
            sa.ForeignKey(
                "organizations.id",
                ondelete="CASCADE",
                name="fk_executive_reports_organization_id_organizations",
            ),
            nullable=False,
        ),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("facts", postgresql.JSONB(), nullable=False),
        sa.Column("facts_hash", sa.String(64), nullable=False),
        sa.Column(
            "task_id",
            sa.Uuid(),
            sa.ForeignKey(
                "tasks.id", ondelete="SET NULL", name="fk_executive_reports_task_id_tasks"
            ),
        ),
        sa.Column("agent_name", sa.String(80)),
        sa.Column(
            "requested_by_id",
            sa.Uuid(),
            sa.ForeignKey(
                "users.id", ondelete="SET NULL", name="fk_executive_reports_requested_by_id_users"
            ),
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("period_end >= period_start", name="ck_executive_reports_period"),
        sa.CheckConstraint("facts_hash ~ '^[0-9a-f]{64}$'", name="ck_executive_reports_hash"),
    )
    op.create_index(
        "ix_executive_reports_org_created", "executive_reports", ["organization_id", "created_at"]
    )
    # No UPDATE: a report's facts are fixed once created.
    op.execute(f"GRANT SELECT, INSERT, DELETE ON executive_reports TO {APP_ROLE}")
    op.execute("ALTER TABLE executive_reports ENABLE ROW LEVEL SECURITY")
    op.execute(
        f"CREATE POLICY executive_reports_select ON executive_reports FOR SELECT TO {APP_ROLE} "
        f"USING ({TENANT})"
    )
    op.execute(
        f"CREATE POLICY executive_reports_insert ON executive_reports FOR INSERT TO {APP_ROLE} "
        f"WITH CHECK ({MEMBER})"
    )
    op.execute(
        f"CREATE POLICY executive_reports_delete ON executive_reports FOR DELETE TO {APP_ROLE} "
        f"USING ({ADMIN})"
    )


def downgrade() -> None:
    op.drop_table("executive_reports")
