"""Workflows triggered by new email (Gmail, Outlook) or Slack messages.

* ``workflow_trigger`` gains ``inbox`` and ``slack``.
* ``workflows.trigger_config`` says what to watch; ``trigger_cursor`` is the newest item
  already handled (so nothing older ever triggers a run, and nothing triggers twice);
  ``last_polled_at`` / ``poll_error`` report the poller's state honestly.

Downgrade deletes inbox/slack workflows; PostgreSQL can't drop enum values, so those stay.

Revision ID: 0016
Revises: 0015
Create Date: 2026-12-12
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0016"
down_revision: str | None = "0015"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE workflow_trigger ADD VALUE IF NOT EXISTS 'inbox'")
        op.execute("ALTER TYPE workflow_trigger ADD VALUE IF NOT EXISTS 'slack'")
    op.add_column("workflows", sa.Column("trigger_config", postgresql.JSONB()))
    op.add_column("workflows", sa.Column("trigger_cursor", sa.String(64)))
    op.add_column("workflows", sa.Column("last_polled_at", sa.DateTime(timezone=True)))
    op.add_column("workflows", sa.Column("poll_error", sa.String(300)))
    op.create_check_constraint(
        "ck_workflows_inbound_config",
        "workflows",
        "trigger_type NOT IN ('inbox', 'slack') OR "
        "(trigger_config IS NOT NULL AND trigger_cursor IS NOT NULL)",
    )
    op.create_index(
        "ix_workflows_inbound",
        "workflows",
        ["last_polled_at"],
        postgresql_where=sa.text("status = 'active' AND trigger_type IN ('inbox', 'slack')"),
    )


def downgrade() -> None:
    op.drop_index("ix_workflows_inbound", table_name="workflows")
    op.execute("DELETE FROM workflows WHERE trigger_type IN ('inbox', 'slack')")
    op.drop_constraint("ck_workflows_inbound_config", "workflows", type_="check")
    for column in ("poll_error", "last_polled_at", "trigger_cursor", "trigger_config"):
        op.drop_column("workflows", column)
