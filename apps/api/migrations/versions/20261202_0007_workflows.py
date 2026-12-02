"""Workflows: saved multi-step agent procedures with manual, schedule and event triggers.

Each step of a run is executed as an ordinary task, so tool policy, approvals,
usage accounting and the audit trail apply unchanged. ``tasks.workflow_run_id``
and ``tasks.workflow_step`` link a task to its run; the unique index makes
starting the same step twice impossible even if the worker crashes mid-advance.

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-02
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

APP_ROLE = "nexus_app"
TENANT = "organization_id = app_current_org_id() AND organization_id IN (SELECT app_user_org_ids())"
ADMIN = f"{TENANT} AND app_has_org_role(organization_id, 'admin')"


def _ts(name: str, *, nullable: bool = True, default: bool = False) -> sa.Column[object]:
    return sa.Column(
        name,
        sa.DateTime(timezone=True),
        nullable=nullable,
        server_default=sa.func.now() if default else None,
    )


def _fk(column: str, target: str, ondelete: str, table: str, *, nullable: bool) -> sa.Column[object]:
    ref_table = target.split(".")[0]
    return sa.Column(
        column,
        sa.Uuid(),
        sa.ForeignKey(target, ondelete=ondelete, name=f"fk_{table}_{column}_{ref_table}"),
        nullable=nullable,
    )


def upgrade() -> None:
    status = postgresql.ENUM("active", "paused", name="workflow_status")
    trigger = postgresql.ENUM("manual", "schedule", "event", name="workflow_trigger")
    run_status = postgresql.ENUM(
        "running", "succeeded", "failed", "cancelled", name="workflow_run_status"
    )
    for enum in (status, trigger, run_status):
        enum.create(op.get_bind(), checkfirst=True)
    status_col = postgresql.ENUM(name="workflow_status", create_type=False)
    trigger_col = postgresql.ENUM(name="workflow_trigger", create_type=False)
    run_status_col = postgresql.ENUM(name="workflow_run_status", create_type=False)

    op.create_table(
        "workflows",
        sa.Column("id", sa.Uuid(), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        _fk("organization_id", "organizations.id", "CASCADE", "workflows", nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("description", sa.String(500), nullable=False, server_default=""),
        sa.Column("status", status_col, nullable=False),
        sa.Column("trigger_type", trigger_col, nullable=False),
        sa.Column("schedule_interval_minutes", sa.Integer()),
        _ts("next_run_at"),
        sa.Column("hook_token_hash", sa.String(64)),
        sa.Column("steps", postgresql.JSONB(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        _fk("created_by_id", "users.id", "SET NULL", "workflows", nullable=True),
        _fk("updated_by_id", "users.id", "SET NULL", "workflows", nullable=True),
        _ts("created_at", nullable=False, default=True),
        _ts("updated_at", nullable=False, default=True),
        sa.UniqueConstraint("hook_token_hash", name="uq_workflows_hook_token_hash"),
        sa.UniqueConstraint("organization_id", "name", name="uq_workflows_organization_id"),
        sa.CheckConstraint(
            "trigger_type <> 'schedule' OR (schedule_interval_minutes BETWEEN 15 AND 10080)",
            name="ck_workflows_schedule_interval",
        ),
        sa.CheckConstraint(
            "trigger_type <> 'event' OR hook_token_hash IS NOT NULL", name="ck_workflows_event_token"
        ),
        sa.CheckConstraint(
            "jsonb_typeof(steps) = 'array' AND jsonb_array_length(steps) BETWEEN 1 AND 10",
            name="ck_workflows_steps",
        ),
    )
    op.create_index(
        "ix_workflows_due",
        "workflows",
        ["next_run_at"],
        postgresql_where=sa.text("status = 'active' AND trigger_type = 'schedule'"),
    )

    op.create_table(
        "workflow_runs",
        sa.Column("id", sa.Uuid(), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        _fk("organization_id", "organizations.id", "CASCADE", "workflow_runs", nullable=False),
        _fk("workflow_id", "workflows.id", "CASCADE", "workflow_runs", nullable=False),
        sa.Column("workflow_name", sa.String(120), nullable=False),
        sa.Column("workflow_version", sa.Integer(), nullable=False),
        sa.Column("trigger", trigger_col, nullable=False),
        sa.Column("status", run_status_col, nullable=False),
        sa.Column("steps", postgresql.JSONB(), nullable=False),
        sa.Column("current_step", sa.Integer(), nullable=False, server_default="-1"),
        sa.Column("step_results", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("trigger_payload", postgresql.JSONB()),
        _fk("run_as_user_id", "users.id", "SET NULL", "workflow_runs", nullable=True),
        _fk("started_by_id", "users.id", "SET NULL", "workflow_runs", nullable=True),
        sa.Column("result", sa.Text()),
        sa.Column("error_code", sa.String(60)),
        sa.Column("error_message", sa.String(500)),
        _ts("cancel_requested_at"),
        _ts("finished_at"),
        _ts("created_at", nullable=False, default=True),
        _ts("updated_at", nullable=False, default=True),
    )
    op.create_index(
        "ix_workflow_runs_workflow_created", "workflow_runs", ["workflow_id", "created_at"]
    )
    op.create_index(
        "ix_workflow_runs_active",
        "workflow_runs",
        ["created_at"],
        postgresql_where=sa.text("status = 'running'"),
    )

    op.add_column(
        "tasks",
        sa.Column(
            "workflow_run_id",
            sa.Uuid(),
            sa.ForeignKey(
                "workflow_runs.id", ondelete="SET NULL", name="fk_tasks_workflow_run_id_workflow_runs"
            ),
        ),
    )
    op.add_column("tasks", sa.Column("workflow_step", sa.Integer()))
    op.create_index(
        "uq_tasks_workflow_step",
        "tasks",
        ["workflow_run_id", "workflow_step"],
        unique=True,
        postgresql_where=sa.text("workflow_run_id IS NOT NULL"),
    )

    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON workflows TO {APP_ROLE}")
    op.execute(f"GRANT SELECT, INSERT, UPDATE ON workflow_runs TO {APP_ROLE}")
    for table in ("workflows", "workflow_runs"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY {table}_select ON {table} FOR SELECT TO {APP_ROLE} USING ({TENANT})")
    op.execute(f"CREATE POLICY workflows_insert ON workflows FOR INSERT TO {APP_ROLE} WITH CHECK ({ADMIN})")
    op.execute(
        f"CREATE POLICY workflows_update ON workflows FOR UPDATE TO {APP_ROLE} "
        f"USING ({ADMIN}) WITH CHECK ({ADMIN})"
    )
    op.execute(f"CREATE POLICY workflows_delete ON workflows FOR DELETE TO {APP_ROLE} USING ({ADMIN})")
    # A person can start a run only as themselves; scheduled and event runs are
    # created by the worker / hook endpoint for the workflow's owner.
    op.execute(
        f"CREATE POLICY workflow_runs_insert ON workflow_runs FOR INSERT TO {APP_ROLE} WITH CHECK ("
        f"{TENANT} AND app_has_org_role(organization_id, 'member') "
        f"AND started_by_id = app_current_user_id() AND run_as_user_id = app_current_user_id())"
    )
    op.execute(
        f"CREATE POLICY workflow_runs_update ON workflow_runs FOR UPDATE TO {APP_ROLE} "
        f"USING ({TENANT} AND (run_as_user_id = app_current_user_id() "
        f"OR app_has_org_role(organization_id, 'admin'))) WITH CHECK ({TENANT})"
    )


def downgrade() -> None:
    op.drop_index("uq_tasks_workflow_step", table_name="tasks")
    op.drop_column("tasks", "workflow_step")
    op.drop_column("tasks", "workflow_run_id")
    op.drop_table("workflow_runs")
    op.drop_table("workflows")
    for name in ("workflow_run_status", "workflow_trigger", "workflow_status"):
        postgresql.ENUM(name=name).drop(op.get_bind(), checkfirst=True)
