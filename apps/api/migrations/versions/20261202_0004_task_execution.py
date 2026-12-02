"""Task execution: tasks, agent runs, tool calls and run events, with RLS.

Writes to runs, tool calls and events come from the worker acting *as the
task's creator* inside a tenant session, so insert policies require that the
current user created the task. The worker's only RLS-bypassing operation is
claiming queued tasks.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-02
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

APP_ROLE = "nexus_app"
TENANT = "organization_id = app_current_org_id() AND organization_id IN (SELECT app_user_org_ids())"
OWN_TASK = (
    "EXISTS (SELECT 1 FROM tasks t WHERE t.id = task_id "
    "AND t.created_by_id = app_current_user_id())"
)


def _ts(name: str, *, nullable: bool = True, default: bool = False) -> sa.Column[object]:
    return sa.Column(
        name,
        sa.DateTime(timezone=True),
        server_default=sa.func.now() if default else None,
        nullable=nullable,
    )


def _pk() -> sa.Column[object]:
    return sa.Column("id", sa.Uuid(), primary_key=True, server_default=sa.text("gen_random_uuid()"))


def _fk(table: str, column: str, target: str, ondelete: str, *, nullable: bool) -> sa.Column[object]:
    ref_table = target.split(".")[0]
    return sa.Column(
        column,
        sa.Uuid(),
        sa.ForeignKey(target, ondelete=ondelete, name=f"fk_{table}_{column}_{ref_table}"),
        nullable=nullable,
    )


def _tokens() -> list[sa.Column[object]]:
    return [
        sa.Column("input_tokens", sa.Integer(), server_default="0", nullable=False),
        sa.Column("output_tokens", sa.Integer(), server_default="0", nullable=False),
    ]


def upgrade() -> None:
    task_status = postgresql.ENUM(
        "queued", "running", "succeeded", "failed", "cancelled", name="task_status", create_type=False
    )
    run_status = postgresql.ENUM(
        "running", "succeeded", "failed", "cancelled", name="run_status", create_type=False
    )
    task_status.create(op.get_bind(), checkfirst=True)
    run_status.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "tasks",
        _pk(),
        _fk("tasks", "organization_id", "organizations.id", "CASCADE", nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        _fk("tasks", "follow_up_of_id", "tasks.id", "SET NULL", nullable=True),
        _fk("tasks", "created_by_id", "users.id", "SET NULL", nullable=True),
        _fk("tasks", "agent_id", "agents.id", "SET NULL", nullable=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("input", sa.Text(), nullable=False),
        sa.Column("status", task_status, nullable=False),
        sa.Column("result", sa.Text()),
        sa.Column("error_code", sa.String(60)),
        sa.Column("error_message", sa.String(500)),
        *_tokens(),
        _ts("cancel_requested_at"),
        _ts("started_at"),
        _ts("finished_at"),
        sa.Column("worker_id", sa.String(100)),
        _ts("lease_expires_at"),
        _ts("created_at", nullable=False, default=True),
        _ts("updated_at", nullable=False, default=True),
    )
    op.create_index("ix_tasks_org_created", "tasks", ["organization_id", "created_at"])
    op.create_index("ix_tasks_queue", "tasks", ["status", "created_at"])
    op.create_index("ix_tasks_conversation", "tasks", ["conversation_id", "created_at"])

    op.create_table(
        "agent_runs",
        _pk(),
        _fk("agent_runs", "organization_id", "organizations.id", "CASCADE", nullable=False),
        _fk("agent_runs", "task_id", "tasks.id", "CASCADE", nullable=False),
        _fk("agent_runs", "parent_run_id", "agent_runs.id", "CASCADE", nullable=True),
        _fk("agent_runs", "agent_id", "agents.id", "SET NULL", nullable=True),
        sa.Column("agent_name", sa.String(80), nullable=False),
        sa.Column("agent_version", sa.Integer(), nullable=False),
        sa.Column("depth", sa.Integer(), nullable=False),
        sa.Column("status", run_status, nullable=False),
        sa.Column("model_id", sa.String(80), nullable=False),
        sa.Column("input", sa.Text(), nullable=False),
        sa.Column("output", sa.Text()),
        sa.Column("stop_reason", sa.String(30)),
        sa.Column("steps", sa.Integer(), server_default="0", nullable=False),
        *_tokens(),
        sa.Column("cache_read_input_tokens", sa.Integer(), server_default="0", nullable=False),
        sa.Column("cache_creation_input_tokens", sa.Integer(), server_default="0", nullable=False),
        sa.Column("error_code", sa.String(60)),
        sa.Column("error_message", sa.String(500)),
        _ts("started_at", nullable=False, default=True),
        _ts("finished_at"),
    )
    op.create_index("ix_agent_runs_task", "agent_runs", ["task_id", "started_at"])

    op.create_table(
        "tool_calls",
        _pk(),
        _fk("tool_calls", "organization_id", "organizations.id", "CASCADE", nullable=False),
        _fk("tool_calls", "task_id", "tasks.id", "CASCADE", nullable=False),
        _fk("tool_calls", "run_id", "agent_runs.id", "CASCADE", nullable=False),
        sa.Column("tool_name", sa.String(100), nullable=False),
        sa.Column("level", sa.Integer()),
        sa.Column("decision", sa.String(30), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("input", postgresql.JSONB(), nullable=False),
        sa.Column("output", postgresql.JSONB()),
        sa.Column("error", sa.String(500)),
        _ts("started_at", nullable=False, default=True),
        _ts("finished_at"),
    )
    op.create_index("ix_tool_calls_run_id", "tool_calls", ["run_id"])

    op.create_table(
        "run_events",
        _pk(),
        _fk("run_events", "organization_id", "organizations.id", "CASCADE", nullable=False),
        _fk("run_events", "task_id", "tasks.id", "CASCADE", nullable=False),
        _fk("run_events", "run_id", "agent_runs.id", "CASCADE", nullable=True),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("type", sa.String(50), nullable=False),
        sa.Column("message", sa.String(500), nullable=False),
        sa.Column("data", postgresql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        _ts("created_at", nullable=False, default=True),
        sa.UniqueConstraint("task_id", "seq", name="uq_run_events_task_id"),
    )
    op.create_index("ix_run_events_task_seq", "run_events", ["task_id", "seq"])

    op.execute(f"GRANT SELECT, INSERT, UPDATE ON tasks, agent_runs, tool_calls TO {APP_ROLE}")
    op.execute(f"GRANT SELECT, INSERT ON run_events TO {APP_ROLE}")

    for table in ("tasks", "agent_runs", "tool_calls", "run_events"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY {table}_select ON {table} FOR SELECT TO {APP_ROLE} USING ({TENANT})")

    op.execute(
        f"CREATE POLICY tasks_insert ON tasks FOR INSERT TO {APP_ROLE} WITH CHECK ("
        f"{TENANT} AND created_by_id = app_current_user_id() "
        f"AND app_has_org_role(organization_id, 'member'))"
    )
    op.execute(
        f"CREATE POLICY tasks_update ON tasks FOR UPDATE TO {APP_ROLE} "
        f"USING ({TENANT} AND (created_by_id = app_current_user_id() "
        f"OR app_has_org_role(organization_id, 'admin'))) WITH CHECK ({TENANT})"
    )
    for table in ("agent_runs", "tool_calls"):
        op.execute(
            f"CREATE POLICY {table}_insert ON {table} FOR INSERT TO {APP_ROLE} "
            f"WITH CHECK ({TENANT} AND {OWN_TASK})"
        )
        op.execute(
            f"CREATE POLICY {table}_update ON {table} FOR UPDATE TO {APP_ROLE} "
            f"USING ({TENANT} AND {OWN_TASK}) WITH CHECK ({TENANT} AND {OWN_TASK})"
        )
    op.execute(
        f"CREATE POLICY run_events_insert ON run_events FOR INSERT TO {APP_ROLE} "
        f"WITH CHECK ({TENANT} AND {OWN_TASK})"
    )


def downgrade() -> None:
    op.drop_table("run_events")
    op.drop_table("tool_calls")
    op.drop_table("agent_runs")
    op.drop_table("tasks")
    postgresql.ENUM(name="run_status").drop(op.get_bind(), checkfirst=True)
    postgresql.ENUM(name="task_status").drop(op.get_bind(), checkfirst=True)
