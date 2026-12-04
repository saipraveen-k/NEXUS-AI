"""Integrations: HubSpot and QuickBooks imports.

* ``integration_connections`` accepts the ``hubspot`` and ``quickbooks`` providers.
* Contacts and deals record where an imported record came from (``external_source`` and
  ``external_id``), unique per organization, so a re-import never duplicates a record.
* Finance transactions accept ``source = 'quickbooks'`` with the QuickBooks transaction id,
  unique per organization. The ledger stays append-only: a voided import is never re-added.
* ``integration_syncs`` is an immutable record of each import run (who, when, counts).

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-09
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0013"
down_revision: str | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

APP_ROLE = "nexus_app"
TENANT = "organization_id = app_current_org_id() AND organization_id IN (SELECT app_user_org_ids())"
ADMIN = f"{TENANT} AND app_has_org_role(organization_id, 'admin')"
PROVIDERS = "('google_workspace', 'slack', 'hubspot', 'quickbooks')"


def upgrade() -> None:
    op.drop_constraint(
        "ck_integration_connections_provider", "integration_connections", type_="check"
    )
    op.create_check_constraint(
        "ck_integration_connections_provider",
        "integration_connections",
        f"provider IN {PROVIDERS}",
    )

    for table in ("contacts", "deals"):
        op.add_column(table, sa.Column("external_source", sa.String(40)))
        op.add_column(table, sa.Column("external_id", sa.String(100)))
        op.create_check_constraint(
            f"ck_{table}_external",
            table,
            "(external_source IS NULL) = (external_id IS NULL)",
        )
        op.create_index(
            f"uq_{table}_external",
            table,
            ["organization_id", "external_source", "external_id"],
            unique=True,
            postgresql_where=sa.text("external_id IS NOT NULL"),
        )

    op.add_column("finance_transactions", sa.Column("external_id", sa.String(100)))
    op.drop_constraint("ck_finance_transactions_source", "finance_transactions", type_="check")
    op.create_check_constraint(
        "ck_finance_transactions_source",
        "finance_transactions",
        "source IN ('manual', 'import', 'invoice', 'quickbooks')",
    )
    op.create_check_constraint(
        "ck_finance_transactions_external",
        "finance_transactions",
        "(source = 'quickbooks') = (external_id IS NOT NULL)",
    )
    op.create_index(
        "uq_finance_transactions_external",
        "finance_transactions",
        ["organization_id", "source", "external_id"],
        unique=True,
        postgresql_where=sa.text("external_id IS NOT NULL"),
    )

    op.create_table(
        "integration_syncs",
        sa.Column("id", sa.Uuid(), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column(
            "organization_id",
            sa.Uuid(),
            sa.ForeignKey(
                "organizations.id",
                ondelete="CASCADE",
                name="fk_integration_syncs_organization_id_organizations",
            ),
            nullable=False,
        ),
        sa.Column("provider", sa.String(40), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("params", postgresql.JSONB(), nullable=False),
        sa.Column("stats", postgresql.JSONB(), nullable=False),
        sa.Column("error", sa.String(500)),
        sa.Column(
            "started_by_id",
            sa.Uuid(),
            sa.ForeignKey(
                "users.id", ondelete="SET NULL", name="fk_integration_syncs_started_by_id_users"
            ),
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "finished_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("status IN ('succeeded', 'failed')", name="ck_integration_syncs_status"),
        sa.CheckConstraint(
            "provider IN ('hubspot', 'quickbooks')", name="ck_integration_syncs_provider"
        ),
    )
    op.create_index(
        "ix_integration_syncs_org_finished",
        "integration_syncs",
        ["organization_id", "provider", "finished_at"],
    )
    op.execute(f"GRANT SELECT, INSERT ON integration_syncs TO {APP_ROLE}")
    op.execute("ALTER TABLE integration_syncs ENABLE ROW LEVEL SECURITY")
    op.execute(
        f"CREATE POLICY integration_syncs_select ON integration_syncs FOR SELECT TO {APP_ROLE} "
        f"USING ({TENANT})"
    )
    op.execute(
        f"CREATE POLICY integration_syncs_insert ON integration_syncs FOR INSERT TO {APP_ROLE} "
        f"WITH CHECK ({ADMIN})"
    )


def downgrade() -> None:
    op.drop_table("integration_syncs")
    op.drop_index("uq_finance_transactions_external", table_name="finance_transactions")
    op.drop_constraint("ck_finance_transactions_external", "finance_transactions", type_="check")
    op.drop_constraint("ck_finance_transactions_source", "finance_transactions", type_="check")
    op.execute("DELETE FROM finance_transactions WHERE source = 'quickbooks'")
    op.create_check_constraint(
        "ck_finance_transactions_source",
        "finance_transactions",
        "source IN ('manual', 'import', 'invoice')",
    )
    op.drop_column("finance_transactions", "external_id")
    for table in ("contacts", "deals"):
        op.drop_index(f"uq_{table}_external", table_name=table)
        op.drop_constraint(f"ck_{table}_external", table, type_="check")
        op.drop_column(table, "external_id")
        op.drop_column(table, "external_source")
    op.execute("DELETE FROM integration_connections WHERE provider IN ('hubspot', 'quickbooks')")
    op.drop_constraint(
        "ck_integration_connections_provider", "integration_connections", type_="check"
    )
    op.create_check_constraint(
        "ck_integration_connections_provider",
        "integration_connections",
        "provider IN ('google_workspace', 'slack')",
    )
