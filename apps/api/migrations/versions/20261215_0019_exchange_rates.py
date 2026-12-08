"""Exchange rates recorded by people, used to convert finance totals into one currency.

``1 base_currency = rate quote_currency`` on ``effective_on``. Rates are entered (or
corrected by deleting and re-entering) by admins; members read them. Nothing is fetched or
guessed: a conversion without a recorded rate is reported as missing.

Revision ID: 0019
Revises: 0018
Create Date: 2026-12-15
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0019"
down_revision: str | None = "0018"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

APP_ROLE = "nexus_app"
TENANT = "organization_id = app_current_org_id() AND organization_id IN (SELECT app_user_org_ids())"
ADMIN = f"{TENANT} AND app_has_org_role(organization_id, 'admin')"
TABLE = "finance_exchange_rates"


def upgrade() -> None:
    op.create_table(
        TABLE,
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("base_currency", sa.String(3), nullable=False),
        sa.Column("quote_currency", sa.String(3), nullable=False),
        sa.Column("rate", sa.Numeric(24, 10), nullable=False),
        sa.Column("effective_on", sa.Date(), nullable=False),
        sa.Column("source", sa.String(120), nullable=False),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.UniqueConstraint("organization_id", "base_currency", "quote_currency", "effective_on",
                            name=op.f("uq_finance_exchange_rates_pair_day")),
        sa.CheckConstraint("rate > 0", name=op.f("ck_finance_exchange_rates_rate")),
        sa.CheckConstraint("base_currency ~ '^[A-Z]{3}$' AND quote_currency ~ '^[A-Z]{3}$' "
                           "AND base_currency <> quote_currency",
                           name=op.f("ck_finance_exchange_rates_currencies")),
    )
    op.create_index(op.f("ix_finance_exchange_rates_lookup"), TABLE,
                    ["organization_id", "base_currency", "quote_currency", "effective_on"])
    op.execute(f"GRANT SELECT, INSERT, DELETE ON {TABLE} TO {APP_ROLE}")
    op.execute(f"ALTER TABLE {TABLE} ENABLE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY {TABLE}_select ON {TABLE} FOR SELECT TO {APP_ROLE} USING ({TENANT})")
    op.execute(f"CREATE POLICY {TABLE}_insert ON {TABLE} FOR INSERT TO {APP_ROLE} WITH CHECK ({ADMIN})")
    op.execute(f"CREATE POLICY {TABLE}_delete ON {TABLE} FOR DELETE TO {APP_ROLE} USING ({ADMIN})")


def downgrade() -> None:
    op.drop_table(TABLE)
