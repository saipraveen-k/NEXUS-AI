"""Adaptive model routing (NAIE): policies, decisions, attempts and budget reservations.

* Policies: any member reads them, admins write them, at most one is active per organization.
* Decisions and attempts are append-only for the application role.
* Reservations can only change state (column-level UPDATE grant).
* ``agent_versions.routing_mode``: existing versions stay ``fixed``, so nothing changes for
  agents already configured.

Revision ID: 0021
Revises: 0020
Create Date: 2026-12-17
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0021"
down_revision: str | None = "0020"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

APP_ROLE = "nexus_app"
TENANT = "organization_id = app_current_org_id() AND organization_id IN (SELECT app_user_org_ids())"
IS_ADMIN = "app_has_org_role(organization_id, 'admin')"
ADMIN = f"{TENANT} AND {IS_ADMIN}"
OWN_TASK = (
    "EXISTS (SELECT 1 FROM tasks t WHERE t.id = task_id AND t.created_by_id = app_current_user_id())"
)
# Task work is written as the task's creator. Rows without a task are agent test runs (admins).
OWN_WORK = f"{TENANT} AND ({OWN_TASK} OR (task_id IS NULL AND {IS_ADMIN}))"

POLICIES = "model_routing_policies"
DECISIONS = "model_routing_decisions"
ATTEMPTS = "model_execution_attempts"
RESERVATIONS = "model_budget_reservations"


def _id() -> sa.Column[object]:
    return sa.Column(
        "id",
        postgresql.UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )


def _fk(name: str, target: str, *, ondelete: str = "CASCADE", nullable: bool = False) -> sa.Column[object]:
    return sa.Column(
        name,
        postgresql.UUID(as_uuid=True),
        sa.ForeignKey(target, ondelete=ondelete),
        nullable=nullable,
    )


def _ts(name: str) -> sa.Column[object]:
    return sa.Column(
        name, sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")
    )


def _usd(name: str) -> sa.Column[object]:
    return sa.Column(name, sa.Numeric(12, 6))


def _check(table: str, name: str, sql: str) -> sa.CheckConstraint:
    return sa.CheckConstraint(sql, name=op.f(f"ck_{table}_{name}"))


def upgrade() -> None:
    op.add_column(
        "agent_versions",
        sa.Column("routing_mode", sa.String(10), nullable=False, server_default="fixed"),
    )
    op.create_check_constraint(
        op.f("ck_agent_versions_routing_mode"),
        "agent_versions",
        "routing_mode IN ('adaptive', 'fixed')",
    )

    op.create_table(
        POLICIES,
        _id(),
        _fk("organization_id", "organizations.id"),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("routing_mode", sa.String(10), nullable=False, server_default="adaptive"),
        sa.Column("optimization", sa.String(10), nullable=False, server_default="balanced"),
        sa.Column("enabled_providers", postgresql.JSONB()),
        sa.Column("allowed_models", postgresql.JSONB()),
        sa.Column(
            "excluded_models", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'")
        ),
        _usd("monthly_budget_usd"),
        _usd("max_task_cost_usd"),
        _usd("max_attempt_cost_usd"),
        sa.Column(
            "provider_budgets_usd",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.Column("escalation_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("max_escalations", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("failover_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("min_quality_score", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("privacy_policy", sa.String(30), nullable=False, server_default="standard"),
        sa.Column("scoring", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'")),
        _fk("updated_by_id", "users.id", ondelete="SET NULL", nullable=True),
        _ts("created_at"),
        _ts("updated_at"),
        sa.UniqueConstraint("organization_id", "name", name=op.f("uq_model_routing_policies_name")),
        _check(POLICIES, "mode", "routing_mode IN ('adaptive', 'fixed')"),
        _check(
            POLICIES, "optimization", "optimization IN ('balanced', 'quality', 'cost', 'speed')"
        ),
        _check(
            POLICIES,
            "privacy",
            "privacy_policy IN ('standard', 'protect_sensitive', 'no_free_tier')",
        ),
        _check(POLICIES, "escalations", "max_escalations BETWEEN 0 AND 3"),
        _check(POLICIES, "quality", "min_quality_score BETWEEN 0 AND 100"),
        _check(
            POLICIES,
            "budgets",
            "COALESCE(monthly_budget_usd, 0) >= 0 AND COALESCE(max_task_cost_usd, 0) >= 0 "
            "AND COALESCE(max_attempt_cost_usd, 0) >= 0",
        ),
    )
    op.create_index(
        op.f("uq_model_routing_policies_active"),
        POLICIES,
        ["organization_id"],
        unique=True,
        postgresql_where=sa.text("is_active"),
    )

    op.create_table(
        DECISIONS,
        _id(),
        _fk("organization_id", "organizations.id"),
        _fk("task_id", "tasks.id", nullable=True),
        _fk("agent_run_id", "agent_runs.id", nullable=True),
        sa.Column("agent_name", sa.String(80), nullable=False),
        _fk("policy_id", f"{POLICIES}.id", ondelete="SET NULL", nullable=True),
        sa.Column("policy_version", sa.Integer(), nullable=False),
        sa.Column("routing_mode", sa.String(10), nullable=False),
        sa.Column("trigger", sa.String(20), nullable=False),
        sa.Column("complexity_score", sa.Numeric(4, 1), nullable=False),
        sa.Column("complexity_class", sa.String(10), nullable=False),
        sa.Column("analysis", postgresql.JSONB(), nullable=False),
        sa.Column("selected_model_id", sa.String(80)),
        sa.Column("selected_provider", sa.String(40)),
        sa.Column("candidate_models", postgresql.JSONB(), nullable=False),
        sa.Column("decision_reason", sa.String(500), nullable=False),
        _usd("estimated_cost_usd"),
        sa.Column("escalation_number", sa.Integer(), nullable=False, server_default="0"),
        _ts("created_at"),
        _check(DECISIONS, "score", "complexity_score BETWEEN 0 AND 100"),
        _check(DECISIONS, "class", "complexity_class IN ('simple', 'moderate', 'complex')"),
        _check(
            DECISIONS,
            "trigger",
            "trigger IN ('initial', 'escalation', 'failover', 'reroute')",
        ),
        _check(DECISIONS, "escalation", "escalation_number BETWEEN 0 AND 3"),
    )
    op.create_index(
        op.f("ix_model_routing_decisions_org_created"), DECISIONS, ["organization_id", "created_at"]
    )
    op.create_index(op.f("ix_model_routing_decisions_task"), DECISIONS, ["task_id"])

    op.create_table(
        ATTEMPTS,
        _id(),
        _fk("organization_id", "organizations.id"),
        _fk("routing_decision_id", f"{DECISIONS}.id"),
        _fk("task_id", "tasks.id", nullable=True),
        sa.Column("model_id", sa.String(80), nullable=False),
        sa.Column("provider", sa.String(40), nullable=False),
        sa.Column("attempt_number", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("input_tokens", sa.Integer()),
        sa.Column("output_tokens", sa.Integer()),
        _usd("estimated_cost_usd"),
        sa.Column("cost_status", sa.String(20), nullable=False),
        sa.Column("latency_ms", sa.Integer(), nullable=False),
        sa.Column("failure_code", sa.String(60)),
        sa.Column("evaluation_score", sa.Integer()),
        sa.Column("evaluation_reason", sa.String(60)),
        sa.Column("escalation_reason", sa.String(60)),
        _ts("started_at"),
        _ts("completed_at"),
        sa.UniqueConstraint(
            "routing_decision_id", "attempt_number", name=op.f("uq_model_execution_attempts_number")
        ),
        _check(ATTEMPTS, "status", "status IN ('succeeded', 'failed', 'cancelled')"),
        # Unknown cost is stated as unknown, never stored as a number.
        _check(
            ATTEMPTS,
            "cost",
            "(cost_status = 'unknown') = (estimated_cost_usd IS NULL) "
            "AND cost_status IN ('calculated', 'free_tier', 'unknown')",
        ),
        _check(ATTEMPTS, "evaluation", "evaluation_score BETWEEN 0 AND 100"),
    )
    op.create_index(
        op.f("ix_model_execution_attempts_org_started"), ATTEMPTS, ["organization_id", "started_at"]
    )
    op.create_index(op.f("ix_model_execution_attempts_task"), ATTEMPTS, ["task_id"])

    op.create_table(
        RESERVATIONS,
        _id(),
        _fk("organization_id", "organizations.id"),
        _fk("task_id", "tasks.id", nullable=True),
        _fk("routing_decision_id", f"{DECISIONS}.id"),
        sa.Column("provider", sa.String(40), nullable=False),
        sa.Column("model_id", sa.String(80), nullable=False),
        _usd("reserved_usd"),
        sa.Column("status", sa.String(20), nullable=False, server_default="reserved"),
        _usd("actual_usd"),
        _ts("created_at"),
        sa.Column("settled_at", sa.DateTime(timezone=True)),
        _check(RESERVATIONS, "status", "status IN ('reserved', 'settled', 'released')"),
        _check(
            RESERVATIONS,
            "amounts",
            "COALESCE(reserved_usd, 0) >= 0 AND COALESCE(actual_usd, 0) >= 0",
        ),
    )
    op.create_index(
        op.f("ix_model_budget_reservations_org_created"),
        RESERVATIONS,
        ["organization_id", "created_at"],
    )
    op.create_index(op.f("ix_model_budget_reservations_task"), RESERVATIONS, ["task_id"])

    op.execute(f"GRANT SELECT, INSERT, UPDATE ON {POLICIES} TO {APP_ROLE}")
    op.execute(f"GRANT SELECT, INSERT ON {DECISIONS}, {ATTEMPTS}, {RESERVATIONS} TO {APP_ROLE}")
    op.execute(f"GRANT UPDATE (status, actual_usd, settled_at) ON {RESERVATIONS} TO {APP_ROLE}")

    for table in (POLICIES, DECISIONS, ATTEMPTS, RESERVATIONS):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY {table}_select ON {table} FOR SELECT TO {APP_ROLE} USING ({TENANT})"
        )
    op.execute(
        f"CREATE POLICY {POLICIES}_insert ON {POLICIES} FOR INSERT TO {APP_ROLE} "
        f"WITH CHECK ({ADMIN})"
    )
    op.execute(
        f"CREATE POLICY {POLICIES}_update ON {POLICIES} FOR UPDATE TO {APP_ROLE} "
        f"USING ({ADMIN}) WITH CHECK ({ADMIN})"
    )
    op.execute(
        f"CREATE POLICY {DECISIONS}_insert ON {DECISIONS} FOR INSERT TO {APP_ROLE} "
        f"WITH CHECK ({OWN_WORK})"
    )
    for table in (ATTEMPTS, RESERVATIONS):
        # The decision must belong to the same organization (RLS also applies to this lookup).
        op.execute(
            f"CREATE POLICY {table}_insert ON {table} FOR INSERT TO {APP_ROLE} "
            f"WITH CHECK ({OWN_WORK} AND EXISTS (SELECT 1 FROM {DECISIONS} d "
            f"WHERE d.id = routing_decision_id AND d.organization_id = {table}.organization_id))"
        )
    op.execute(
        f"CREATE POLICY {RESERVATIONS}_update ON {RESERVATIONS} FOR UPDATE TO {APP_ROLE} "
        f"USING ({OWN_WORK}) WITH CHECK ({OWN_WORK})"
    )


def downgrade() -> None:
    op.drop_table(RESERVATIONS)
    op.drop_table(ATTEMPTS)
    op.drop_table(DECISIONS)
    op.drop_table(POLICIES)
    op.drop_constraint(op.f("ck_agent_versions_routing_mode"), "agent_versions", type_="check")
    op.drop_column("agent_versions", "routing_mode")
