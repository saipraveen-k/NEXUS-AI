"""Finance: ledger transactions, CSV imports, monthly budgets and invoices.

Accounting controls enforced by the database:

* Transactions are never edited or deleted. A wrong entry is voided (admin only):
  the application role can update only the three void columns, and only once.
* Imports are recorded with a content hash so the same file cannot be imported twice.
* Budgets are admin-managed; invoices are written by members.
* Money is integer minor units with an ISO currency; totals never mix currencies.

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-05
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

APP_ROLE = "nexus_app"
TENANT = "organization_id = app_current_org_id() AND organization_id IN (SELECT app_user_org_ids())"
MEMBER = f"{TENANT} AND app_has_org_role(organization_id, 'member')"
ADMIN = f"{TENANT} AND app_has_org_role(organization_id, 'admin')"

ENUMS = {
    "finance_entry_kind": ("income", "expense"),
    "invoice_status": ("draft", "sent", "paid", "void"),
}


def _enum(name: str) -> postgresql.ENUM:
    return postgresql.ENUM(name=name, create_type=False)


def _pk() -> sa.Column[object]:
    return sa.Column("id", sa.Uuid(), primary_key=True, server_default=sa.text("gen_random_uuid()"))


def _fk(table: str, column: str, target: str, ondelete: str, *, nullable: bool = True) -> sa.Column[object]:
    ref = target.split(".")[0]
    return sa.Column(
        column,
        sa.Uuid(),
        sa.ForeignKey(target, ondelete=ondelete, name=f"fk_{table}_{column}_{ref}"),
        nullable=nullable,
    )


def _org(table: str) -> sa.Column[object]:
    return _fk(table, "organization_id", "organizations.id", "CASCADE", nullable=False)


def _currency(table: str) -> list[sa.Column[object] | sa.CheckConstraint]:
    return [
        sa.Column("currency", sa.String(3), nullable=False),
        sa.CheckConstraint("currency ~ '^[A-Z]{3}$'", name=f"ck_{table}_currency"),
    ]


def _created() -> sa.Column[object]:
    return sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def _updated() -> sa.Column[object]:
    return sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def upgrade() -> None:
    bind = op.get_bind()
    for name, values in ENUMS.items():
        postgresql.ENUM(*values, name=name).create(bind, checkfirst=True)

    op.create_table(
        "finance_imports",
        _pk(),
        _org("finance_imports"),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("row_count", sa.Integer(), nullable=False),
        _fk("finance_imports", "created_by_id", "users.id", "SET NULL"),
        _created(),
        sa.UniqueConstraint("organization_id", "sha256", name="uq_finance_imports_organization_id"),
    )

    op.create_table(
        "finance_invoices",
        _pk(),
        _org("finance_invoices"),
        sa.Column("number", sa.String(40), nullable=False),
        _fk("finance_invoices", "contact_id", "contacts.id", "RESTRICT", nullable=False),
        sa.Column("status", _enum("invoice_status"), nullable=False),
        sa.Column("issue_date", sa.Date(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=False),
        *_currency("finance_invoices"),
        # [{description, quantity, unit_amount_minor, amount_minor}]
        sa.Column("lines", postgresql.JSONB(), nullable=False),
        sa.Column("subtotal_minor", sa.BigInteger(), nullable=False),
        sa.Column("tax_rate_bps", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("tax_minor", sa.BigInteger(), nullable=False),
        sa.Column("total_minor", sa.BigInteger(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("sent_at", sa.DateTime(timezone=True)),
        sa.Column("paid_on", sa.Date()),
        _fk("finance_invoices", "created_by_id", "users.id", "SET NULL"),
        _created(),
        _updated(),
        sa.UniqueConstraint("organization_id", "number", name="uq_finance_invoices_organization_id"),
        sa.CheckConstraint("due_date >= issue_date", name="ck_finance_invoices_dates"),
        sa.CheckConstraint("tax_rate_bps BETWEEN 0 AND 10000", name="ck_finance_invoices_tax_rate"),
        sa.CheckConstraint(
            "subtotal_minor >= 0 AND tax_minor >= 0 AND total_minor = subtotal_minor + tax_minor",
            name="ck_finance_invoices_totals",
        ),
        sa.CheckConstraint("(status = 'paid') = (paid_on IS NOT NULL)", name="ck_finance_invoices_paid"),
    )
    op.create_index("ix_finance_invoices_org_status", "finance_invoices", ["organization_id", "status"])

    op.create_table(
        "finance_transactions",
        _pk(),
        _org("finance_transactions"),
        sa.Column("kind", _enum("finance_entry_kind"), nullable=False),
        sa.Column("occurred_on", sa.Date(), nullable=False),
        sa.Column("description", sa.String(300), nullable=False),
        sa.Column("category", sa.String(60), nullable=False),
        sa.Column("counterparty", sa.String(160)),
        sa.Column("amount_minor", sa.BigInteger(), nullable=False),
        *_currency("finance_transactions"),
        sa.Column("source", sa.String(20), nullable=False),
        _fk("finance_transactions", "import_id", "finance_imports.id", "RESTRICT"),
        _fk("finance_transactions", "invoice_id", "finance_invoices.id", "RESTRICT"),
        _fk("finance_transactions", "created_by_id", "users.id", "SET NULL"),
        _created(),
        sa.Column("voided_at", sa.DateTime(timezone=True)),
        _fk("finance_transactions", "voided_by_id", "users.id", "SET NULL"),
        sa.Column("void_reason", sa.String(300)),
        sa.CheckConstraint("amount_minor > 0", name="ck_finance_transactions_amount"),
        sa.CheckConstraint(
            "source IN ('manual', 'import', 'invoice')", name="ck_finance_transactions_source"
        ),
        sa.CheckConstraint(
            "(voided_at IS NULL) = (void_reason IS NULL)", name="ck_finance_transactions_void"
        ),
    )
    op.create_index(
        "ix_finance_transactions_org_date", "finance_transactions", ["organization_id", "occurred_on"]
    )
    op.create_index(
        "uq_finance_transactions_invoice",
        "finance_transactions",
        ["invoice_id"],
        unique=True,
        postgresql_where=sa.text("invoice_id IS NOT NULL AND voided_at IS NULL"),
    )

    op.create_table(
        "finance_budgets",
        _pk(),
        _org("finance_budgets"),
        sa.Column("category", sa.String(60), nullable=False),
        sa.Column("month", sa.Date(), nullable=False),
        sa.Column("amount_minor", sa.BigInteger(), nullable=False),
        *_currency("finance_budgets"),
        _fk("finance_budgets", "created_by_id", "users.id", "SET NULL"),
        _created(),
        _updated(),
        sa.UniqueConstraint(
            "organization_id", "month", "category", "currency", name="uq_finance_budgets_organization_id"
        ),
        sa.CheckConstraint("EXTRACT(DAY FROM month) = 1", name="ck_finance_budgets_month"),
        sa.CheckConstraint("amount_minor >= 0", name="ck_finance_budgets_amount"),
    )

    # Imports: members record them; nobody edits or deletes them.
    op.execute(f"GRANT SELECT, INSERT ON finance_imports TO {APP_ROLE}")
    # Transactions: members insert; only the void columns can change, by an admin, once.
    op.execute(f"GRANT SELECT, INSERT ON finance_transactions TO {APP_ROLE}")
    op.execute(
        f"GRANT UPDATE (voided_at, voided_by_id, void_reason) ON finance_transactions TO {APP_ROLE}"
    )
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON finance_invoices, finance_budgets TO {APP_ROLE}")

    for table in ("finance_imports", "finance_transactions", "finance_invoices", "finance_budgets"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY {table}_select ON {table} FOR SELECT TO {APP_ROLE} USING ({TENANT})")
    for table in ("finance_imports", "finance_transactions", "finance_invoices"):
        op.execute(f"CREATE POLICY {table}_insert ON {table} FOR INSERT TO {APP_ROLE} WITH CHECK ({MEMBER})")
    op.execute(
        "CREATE POLICY finance_transactions_void ON finance_transactions FOR UPDATE "
        f"TO {APP_ROLE} USING ({ADMIN} AND voided_at IS NULL) "
        f"WITH CHECK ({ADMIN} AND voided_at IS NOT NULL)"
    )
    op.execute(
        f"CREATE POLICY finance_invoices_update ON finance_invoices FOR UPDATE TO {APP_ROLE} "
        f"USING ({MEMBER}) WITH CHECK ({MEMBER})"
    )
    # Only drafts can be deleted, by an admin. Sent and paid invoices are kept (void instead).
    op.execute(
        f"CREATE POLICY finance_invoices_delete ON finance_invoices FOR DELETE TO {APP_ROLE} "
        f"USING ({ADMIN} AND status = 'draft')"
    )
    for action in ("insert", "update", "delete"):
        clause = "WITH CHECK" if action == "insert" else "USING"
        extra = f" WITH CHECK ({ADMIN})" if action == "update" else ""
        op.execute(
            f"CREATE POLICY finance_budgets_{action} ON finance_budgets FOR {action.upper()} "
            f"TO {APP_ROLE} {clause} ({ADMIN}){extra}"
        )


def downgrade() -> None:
    for table in ("finance_budgets", "finance_transactions", "finance_invoices", "finance_imports"):
        op.drop_table(table)
    for name in reversed(ENUMS):
        postgresql.ENUM(name=name).drop(op.get_bind(), checkfirst=True)
