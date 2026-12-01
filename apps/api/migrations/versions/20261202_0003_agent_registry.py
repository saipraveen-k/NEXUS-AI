"""Agent registry: agents, immutable agent versions, usage records, with RLS.

Tenant tables introduced from here on follow one rule: a row is visible only
when it belongs to the organization selected for the request
(``app.org_id``) *and* the caller is a member of that organization.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-02
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

APP_ROLE = "nexus_app"
TENANT = "organization_id = app_current_org_id() AND organization_id IN (SELECT app_user_org_ids())"
AGENT_TYPES = (
    "supervisor",
    "research",
    "sales",
    "customer_success",
    "marketing",
    "finance",
    "operations",
    "executive",
    "knowledge",
    "compliance",
    "custom",
)


def _created_at() -> sa.Column[object]:
    return sa.Column(
        "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )


def _uuid_pk() -> sa.Column[object]:
    return sa.Column(
        "id", sa.Uuid(), primary_key=True, server_default=sa.text("gen_random_uuid()")
    )


def _org_fk(table: str) -> sa.Column[object]:
    return sa.Column(
        "organization_id",
        sa.Uuid(),
        sa.ForeignKey(
            "organizations.id",
            ondelete="CASCADE",
            name=f"fk_{table}_organization_id_organizations",
        ),
        nullable=False,
    )


def _user_fk(table: str, column: str) -> sa.Column[object]:
    return sa.Column(
        column,
        sa.Uuid(),
        sa.ForeignKey("users.id", ondelete="SET NULL", name=f"fk_{table}_{column}_users"),
    )


def upgrade() -> None:
    agent_type = postgresql.ENUM(*AGENT_TYPES, name="agent_type", create_type=False)
    agent_status = postgresql.ENUM("active", "disabled", name="agent_status", create_type=False)
    agent_type.create(op.get_bind(), checkfirst=True)
    agent_status.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "agents",
        _uuid_pk(),
        _org_fk("agents"),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("description", sa.String(300), nullable=False),
        sa.Column("icon", sa.String(40), nullable=False),
        sa.Column("agent_type", agent_type, nullable=False),
        sa.Column("status", agent_status, nullable=False),
        sa.Column("current_version", sa.Integer(), nullable=False),
        _user_fk("agents", "created_by_id"),
        _created_at(),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("organization_id", "name", name="uq_agents_organization_id"),
        sa.CheckConstraint("current_version >= 1", name="ck_agents_current_version_positive"),
    )
    op.create_index("ix_agents_organization_id", "agents", ["organization_id"])

    op.create_table(
        "agent_versions",
        _uuid_pk(),
        _org_fk("agent_versions"),
        sa.Column(
            "agent_id",
            sa.Uuid(),
            sa.ForeignKey(
                "agents.id", ondelete="CASCADE", name="fk_agent_versions_agent_id_agents"
            ),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("instructions", sa.Text(), nullable=False),
        sa.Column("model_provider", sa.String(40), nullable=False),
        sa.Column("model_id", sa.String(80), nullable=False),
        sa.Column("effort", sa.String(10), nullable=False),
        sa.Column("temperature", sa.Float()),
        sa.Column("tools", postgresql.JSONB(), nullable=False),
        sa.Column("limits", postgresql.JSONB(), nullable=False),
        sa.Column("change_note", sa.String(300)),
        _user_fk("agent_versions", "created_by_id"),
        _created_at(),
        sa.UniqueConstraint("agent_id", "version", name="uq_agent_versions_agent_id"),
    )

    op.create_table(
        "usage_records",
        _uuid_pk(),
        _org_fk("usage_records"),
        sa.Column(
            "agent_id",
            sa.Uuid(),
            sa.ForeignKey(
                "agents.id", ondelete="SET NULL", name="fk_usage_records_agent_id_agents"
            ),
        ),
        sa.Column("agent_version", sa.Integer()),
        _user_fk("usage_records", "user_id"),
        sa.Column("source", sa.String(40), nullable=False),
        sa.Column("provider", sa.String(40), nullable=False),
        sa.Column("model_id", sa.String(80), nullable=False),
        sa.Column("input_tokens", sa.Integer(), nullable=False),
        sa.Column("output_tokens", sa.Integer(), nullable=False),
        sa.Column("cache_read_input_tokens", sa.Integer(), nullable=False),
        sa.Column("cache_creation_input_tokens", sa.Integer(), nullable=False),
        _created_at(),
    )
    op.create_index("ix_usage_records_organization_id", "usage_records", ["organization_id"])

    # Privileges: agents are never deleted (disable instead); versions and usage are append-only.
    op.execute(f"GRANT SELECT, INSERT, UPDATE ON agents TO {APP_ROLE}")
    op.execute(f"GRANT SELECT, INSERT ON agent_versions, usage_records TO {APP_ROLE}")

    for table in ("agents", "agent_versions", "usage_records"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY {table}_select ON {table} FOR SELECT TO {APP_ROLE} USING ({TENANT})")

    admin_write = f"{TENANT} AND app_has_org_role(organization_id, 'admin')"
    op.execute(
        f"CREATE POLICY agents_insert ON agents FOR INSERT TO {APP_ROLE} WITH CHECK ({admin_write})"
    )
    op.execute(
        f"CREATE POLICY agents_update ON agents FOR UPDATE TO {APP_ROLE} "
        f"USING ({admin_write}) WITH CHECK ({admin_write})"
    )
    op.execute(
        f"CREATE POLICY agent_versions_insert ON agent_versions FOR INSERT TO {APP_ROLE} "
        f"WITH CHECK ({admin_write} AND EXISTS (SELECT 1 FROM agents a "
        f"WHERE a.id = agent_id AND a.organization_id = agent_versions.organization_id))"
    )
    op.execute(
        f"CREATE POLICY usage_records_insert ON usage_records FOR INSERT TO {APP_ROLE} "
        f"WITH CHECK ({TENANT} AND user_id = app_current_user_id())"
    )


def downgrade() -> None:
    op.drop_table("usage_records")
    op.drop_table("agent_versions")
    op.drop_table("agents")
    postgresql.ENUM(name="agent_status").drop(op.get_bind(), checkfirst=True)
    postgresql.ENUM(name="agent_type").drop(op.get_bind(), checkfirst=True)
