"""Approval gateway, outbound webhooks, internal drafts and organization policy.

Approval integrity: the application role may update only decision and
execution columns. ``payload`` and ``payload_hash`` cannot change after the
request is created, so an approval can only ever authorize the exact payload
that was reviewed.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-02
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

APP_ROLE = "nexus_app"
TENANT = "organization_id = app_current_org_id() AND organization_id IN (SELECT app_user_org_ids())"
ADMIN = f"{TENANT} AND app_has_org_role(organization_id, 'admin')"
MEMBER = f"{TENANT} AND app_has_org_role(organization_id, 'member')"


def _pk() -> sa.Column[object]:
    return sa.Column("id", sa.Uuid(), primary_key=True, server_default=sa.text("gen_random_uuid()"))


def _fk(table: str, column: str, target: str, ondelete: str, *, nullable: bool = True) -> sa.Column[object]:
    return sa.Column(
        column,
        sa.Uuid(),
        sa.ForeignKey(target, ondelete=ondelete, name=f"fk_{table}_{column}_{target.split('.')[0]}"),
        nullable=nullable,
    )


def _ts(name: str, *, required: bool = False) -> sa.Column[object]:
    return sa.Column(
        name,
        sa.DateTime(timezone=True),
        server_default=sa.func.now() if required else None,
        nullable=not required,
    )


def upgrade() -> None:
    op.add_column(
        "organizations",
        sa.Column("settings", postgresql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
    )

    approval_status = postgresql.ENUM(
        "pending", "approved", "rejected", "expired", "executing", "executed", "failed",
        name="approval_status", create_type=False,
    )
    approval_status.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "approvals",
        _pk(),
        _fk("approvals", "organization_id", "organizations.id", "CASCADE", nullable=False),
        _fk("approvals", "task_id", "tasks.id", "SET NULL"),
        _fk("approvals", "run_id", "agent_runs.id", "SET NULL"),
        _fk("approvals", "requested_by_user_id", "users.id", "SET NULL"),
        _fk("approvals", "agent_id", "agents.id", "SET NULL"),
        sa.Column("agent_name", sa.String(80), nullable=False),
        sa.Column("tool_name", sa.String(100), nullable=False),
        sa.Column("level", sa.Integer(), nullable=False),
        sa.Column("risk", sa.String(20), nullable=False),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("context", sa.Text()),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column("payload_hash", sa.String(64), nullable=False),
        sa.Column("status", approval_status, nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        _fk("approvals", "decided_by_id", "users.id", "SET NULL"),
        _ts("decided_at"),
        sa.Column("decision_note", sa.String(500)),
        _ts("executed_at"),
        sa.Column("execution_result", postgresql.JSONB()),
        sa.Column("execution_error", sa.String(500)),
        _ts("created_at", required=True),
        _ts("updated_at", required=True),
        sa.CheckConstraint("level BETWEEN 1 AND 2", name="ck_approvals_level"),
    )
    op.create_index("ix_approvals_org_status", "approvals", ["organization_id", "status", "created_at"])

    op.create_table(
        "webhook_endpoints",
        _pk(),
        _fk("webhook_endpoints", "organization_id", "organizations.id", "CASCADE", nullable=False),
        sa.Column("name", sa.String(60), nullable=False),
        sa.Column("description", sa.String(300), nullable=False),
        sa.Column("url", sa.String(2000), nullable=False),
        sa.Column("secret_encrypted", sa.Text(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        _fk("webhook_endpoints", "created_by_id", "users.id", "SET NULL"),
        _ts("last_delivery_at"),
        sa.Column("last_delivery_status", sa.Integer()),
        _ts("created_at", required=True),
        _ts("updated_at", required=True),
        sa.UniqueConstraint("organization_id", "name", name="uq_webhook_endpoints_organization_id"),
    )
    op.create_index("ix_webhook_endpoints_organization_id", "webhook_endpoints", ["organization_id"])

    op.create_table(
        "drafts",
        _pk(),
        _fk("drafts", "organization_id", "organizations.id", "CASCADE", nullable=False),
        sa.Column("kind", sa.String(30), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        _fk("drafts", "task_id", "tasks.id", "SET NULL"),
        sa.Column("agent_name", sa.String(80)),
        _fk("drafts", "created_by_id", "users.id", "SET NULL"),
        _ts("created_at", required=True),
        _ts("updated_at", required=True),
    )
    op.create_index("ix_drafts_organization_id", "drafts", ["organization_id"])

    op.execute(f"GRANT SELECT, INSERT ON approvals TO {APP_ROLE}")
    op.execute(
        f"GRANT UPDATE (status, decided_by_id, decided_at, decision_note, executed_at, "
        f"execution_result, execution_error, updated_at) ON approvals TO {APP_ROLE}"
    )
    op.execute(f"GRANT SELECT, INSERT, UPDATE ON webhook_endpoints, drafts TO {APP_ROLE}")

    for table in ("approvals", "webhook_endpoints", "drafts"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY {table}_select ON {table} FOR SELECT TO {APP_ROLE} USING ({TENANT})")

    # Approval requests are created by the worker acting as the task's creator.
    op.execute(
        f"CREATE POLICY approvals_insert ON approvals FOR INSERT TO {APP_ROLE} "
        f"WITH CHECK ({TENANT} AND requested_by_user_id = app_current_user_id() "
        f"AND status = 'pending')"
    )
    # Decisions and execution bookkeeping: admins and owners only.
    op.execute(
        f"CREATE POLICY approvals_update ON approvals FOR UPDATE TO {APP_ROLE} "
        f"USING ({ADMIN}) WITH CHECK ({ADMIN})"
    )
    for table in ("webhook_endpoints",):
        op.execute(f"CREATE POLICY {table}_insert ON {table} FOR INSERT TO {APP_ROLE} WITH CHECK ({ADMIN})")
        op.execute(
            f"CREATE POLICY {table}_update ON {table} FOR UPDATE TO {APP_ROLE} "
            f"USING ({TENANT}) WITH CHECK ({TENANT})"
        )
    op.execute(f"CREATE POLICY drafts_insert ON drafts FOR INSERT TO {APP_ROLE} WITH CHECK ({MEMBER})")
    op.execute(
        f"CREATE POLICY drafts_update ON drafts FOR UPDATE TO {APP_ROLE} "
        f"USING ({MEMBER}) WITH CHECK ({MEMBER})"
    )


def downgrade() -> None:
    op.drop_table("drafts")
    op.drop_table("webhook_endpoints")
    op.drop_table("approvals")
    postgresql.ENUM(name="approval_status").drop(op.get_bind(), checkfirst=True)
    op.drop_column("organizations", "settings")
