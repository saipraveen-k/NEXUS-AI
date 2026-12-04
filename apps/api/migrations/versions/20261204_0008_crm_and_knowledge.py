"""CRM (contacts, deals, interactions, referrals) and the knowledge base.

Every table is organization-scoped and protected by RLS: everyone in the
organization reads; members and above write; only admins delete. Money is stored
as integer minor units with an ISO currency, so totals are exact and never mix
currencies. Knowledge chunks carry a generated ``tsvector`` for full-text search.

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-04
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

APP_ROLE = "nexus_app"
TENANT = "organization_id = app_current_org_id() AND organization_id IN (SELECT app_user_org_ids())"
MEMBER = f"{TENANT} AND app_has_org_role(organization_id, 'member')"
ADMIN = f"{TENANT} AND app_has_org_role(organization_id, 'admin')"

ENUMS = {
    "contact_stage": ("lead", "prospect", "customer", "former_customer", "partner"),
    "deal_stage": ("new", "qualified", "proposal", "negotiation", "won", "lost"),
    "interaction_kind": ("note", "call", "meeting", "email", "referral"),
    "referral_direction": ("given", "received"),
    "referral_status": ("open", "contacted", "converted", "closed_lost"),
    "knowledge_document_status": ("ready", "failed"),
}

TABLES = ("contacts", "deals", "interactions", "referrals", "knowledge_documents", "knowledge_chunks")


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


def _timestamps() -> list[sa.Column[object]]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    ]


def _money(table: str) -> list[sa.Column[object] | sa.CheckConstraint]:
    return [
        sa.Column("amount_minor", sa.BigInteger()),
        sa.Column("currency", sa.String(3), nullable=False, server_default="USD"),
        sa.CheckConstraint("amount_minor IS NULL OR amount_minor >= 0", name=f"ck_{table}_amount"),
        sa.CheckConstraint("currency ~ '^[A-Z]{3}$'", name=f"ck_{table}_currency"),
    ]


def upgrade() -> None:
    bind = op.get_bind()
    for name, values in ENUMS.items():
        postgresql.ENUM(*values, name=name).create(bind, checkfirst=True)

    op.create_table(
        "contacts",
        _pk(),
        _org("contacts"),
        sa.Column("full_name", sa.String(160), nullable=False),
        sa.Column("email", sa.String(320)),
        sa.Column("phone", sa.String(40)),
        sa.Column("company", sa.String(160)),
        sa.Column("job_title", sa.String(120)),
        sa.Column("stage", _enum("contact_stage"), nullable=False),
        sa.Column("source", sa.String(60), nullable=False, server_default="manual"),
        sa.Column("notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("next_follow_up_on", sa.Date()),
        _fk("contacts", "owner_id", "users.id", "SET NULL"),
        _fk("contacts", "created_by_id", "users.id", "SET NULL"),
        *_timestamps(),
        sa.CheckConstraint("email IS NULL OR email = lower(email)", name="ck_contacts_email_lowercase"),
    )
    op.create_index("ix_contacts_org_name", "contacts", ["organization_id", "full_name"])
    op.create_index(
        "uq_contacts_org_email",
        "contacts",
        ["organization_id", "email"],
        unique=True,
        postgresql_where=sa.text("email IS NOT NULL"),
    )
    op.create_index(
        "ix_contacts_follow_up",
        "contacts",
        ["organization_id", "next_follow_up_on"],
        postgresql_where=sa.text("next_follow_up_on IS NOT NULL"),
    )

    op.create_table(
        "deals",
        _pk(),
        _org("deals"),
        _fk("deals", "contact_id", "contacts.id", "CASCADE", nullable=False),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("stage", _enum("deal_stage"), nullable=False),
        *_money("deals"),
        sa.Column("expected_close_on", sa.Date()),
        sa.Column("closed_at", sa.DateTime(timezone=True)),
        sa.Column("lost_reason", sa.String(300)),
        _fk("deals", "owner_id", "users.id", "SET NULL"),
        _fk("deals", "created_by_id", "users.id", "SET NULL"),
        *_timestamps(),
    )
    op.create_index("ix_deals_org_stage", "deals", ["organization_id", "stage"])
    op.create_index("ix_deals_contact", "deals", ["contact_id"])

    op.create_table(
        "interactions",
        _pk(),
        _org("interactions"),
        _fk("interactions", "contact_id", "contacts.id", "CASCADE", nullable=False),
        sa.Column("kind", _enum("interaction_kind"), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        # Set when an agent recorded it (through an approved or auto-run tool call).
        sa.Column("recorded_by_agent", sa.String(80)),
        _fk("interactions", "task_id", "tasks.id", "SET NULL"),
        _fk("interactions", "created_by_id", "users.id", "SET NULL"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_interactions_contact_time", "interactions", ["contact_id", "occurred_at"])

    op.create_table(
        "referrals",
        _pk(),
        _org("referrals"),
        sa.Column("direction", _enum("referral_direction"), nullable=False),
        # The member who passed the referral to us, or whom we referred business to.
        _fk("referrals", "partner_contact_id", "contacts.id", "RESTRICT", nullable=False),
        # The person or business being referred.
        _fk("referrals", "referred_contact_id", "contacts.id", "RESTRICT", nullable=False),
        sa.Column("chapter", sa.String(120)),
        sa.Column("status", _enum("referral_status"), nullable=False),
        *_money("referrals"),
        sa.Column("referred_on", sa.Date(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False, server_default=""),
        _fk("referrals", "created_by_id", "users.id", "SET NULL"),
        *_timestamps(),
        sa.CheckConstraint(
            "partner_contact_id <> referred_contact_id", name="ck_referrals_distinct_contacts"
        ),
    )
    op.create_index("ix_referrals_org_date", "referrals", ["organization_id", "referred_on"])

    op.create_table(
        "knowledge_documents",
        _pk(),
        _org("knowledge_documents"),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("source_type", sa.String(20), nullable=False),
        sa.Column("filename", sa.String(255)),
        sa.Column("content_type", sa.String(100), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("status", _enum("knowledge_document_status"), nullable=False),
        sa.Column("chunk_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error", sa.String(300)),
        _fk("knowledge_documents", "created_by_id", "users.id", "SET NULL"),
        *_timestamps(),
        sa.UniqueConstraint("organization_id", "sha256", name="uq_knowledge_documents_organization_id"),
    )

    op.create_table(
        "knowledge_chunks",
        _pk(),
        _org("knowledge_chunks"),
        _fk("knowledge_chunks", "document_id", "knowledge_documents.id", "CASCADE", nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column(
            "search_vector",
            postgresql.TSVECTOR(),
            sa.Computed("to_tsvector('english', content)", persisted=True),
            nullable=False,
        ),
        sa.UniqueConstraint("document_id", "position", name="uq_knowledge_chunks_document_id"),
    )
    op.create_index(
        "ix_knowledge_chunks_search",
        "knowledge_chunks",
        ["search_vector"],
        postgresql_using="gin",
    )
    op.create_index("ix_knowledge_chunks_org", "knowledge_chunks", ["organization_id"])

    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {', '.join(TABLES)} TO {APP_ROLE}")
    for table in TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY {table}_select ON {table} FOR SELECT TO {APP_ROLE} USING ({TENANT})")
        op.execute(f"CREATE POLICY {table}_insert ON {table} FOR INSERT TO {APP_ROLE} WITH CHECK ({MEMBER})")
        op.execute(
            f"CREATE POLICY {table}_update ON {table} FOR UPDATE TO {APP_ROLE} "
            f"USING ({MEMBER}) WITH CHECK ({MEMBER})"
        )
        # Chunks are deleted with their document; everything else needs an admin.
        op.execute(f"CREATE POLICY {table}_delete ON {table} FOR DELETE TO {APP_ROLE} USING ({ADMIN})")
    # Interactions are an append-only history: no edits.
    op.execute("DROP POLICY interactions_update ON interactions")
    op.execute(f"REVOKE UPDATE ON interactions FROM {APP_ROLE}")


def downgrade() -> None:
    for table in reversed(TABLES):
        op.drop_table(table)
    for name in reversed(ENUMS):
        postgresql.ENUM(name=name).drop(op.get_bind(), checkfirst=True)
