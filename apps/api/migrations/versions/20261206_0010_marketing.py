"""Marketing: campaigns, content with hash-bound review approvals, and recorded results.

Controls enforced by the database:

* Content can only be approved, scheduled or published while ``approved_hash`` equals
  ``content_hash`` and an approver is recorded. Editing approved content changes its hash,
  so the old approval no longer authorizes scheduling or publishing.
* Published content keeps its publication record (time, and URL if given).
* Results are entered by people; nothing is imported or estimated.

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

APP_ROLE = "nexus_app"
TENANT = "organization_id = app_current_org_id() AND organization_id IN (SELECT app_user_org_ids())"
MEMBER = f"{TENANT} AND app_has_org_role(organization_id, 'member')"
ADMIN = f"{TENANT} AND app_has_org_role(organization_id, 'admin')"

ENUMS = {
    "campaign_status": ("planned", "active", "completed", "archived"),
    "content_status": (
        "idea",
        "draft",
        "in_review",
        "approved",
        "scheduled",
        "published",
        "cancelled",
    ),
}
CHANNELS = ("email", "blog", "linkedin", "x", "facebook", "instagram", "newsletter", "other")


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


def _ts(name: str) -> sa.Column[object]:
    return sa.Column(name, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def upgrade() -> None:
    bind = op.get_bind()
    for name, values in ENUMS.items():
        postgresql.ENUM(*values, name=name).create(bind, checkfirst=True)

    op.create_table(
        "marketing_campaigns",
        _pk(),
        _org("marketing_campaigns"),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("objective", sa.Text(), nullable=False, server_default=""),
        sa.Column("status", _enum("campaign_status"), nullable=False),
        sa.Column("start_on", sa.Date()),
        sa.Column("end_on", sa.Date()),
        sa.Column("budget_minor", sa.BigInteger()),
        sa.Column("currency", sa.String(3), nullable=False),
        _fk("marketing_campaigns", "owner_id", "users.id", "SET NULL"),
        _fk("marketing_campaigns", "created_by_id", "users.id", "SET NULL"),
        _ts("created_at"),
        _ts("updated_at"),
        sa.UniqueConstraint("organization_id", "name", name="uq_marketing_campaigns_organization_id"),
        sa.CheckConstraint("currency ~ '^[A-Z]{3}$'", name="ck_marketing_campaigns_currency"),
        sa.CheckConstraint(
            "budget_minor IS NULL OR budget_minor >= 0", name="ck_marketing_campaigns_budget"
        ),
        sa.CheckConstraint(
            "start_on IS NULL OR end_on IS NULL OR end_on >= start_on",
            name="ck_marketing_campaigns_dates",
        ),
    )

    channel_list = ", ".join(f"'{c}'" for c in CHANNELS)
    op.create_table(
        "marketing_content",
        _pk(),
        _org("marketing_content"),
        _fk("marketing_content", "campaign_id", "marketing_campaigns.id", "RESTRICT"),
        sa.Column("channel", sa.String(20), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("status", _enum("content_status"), nullable=False),
        # sha256 of channel, title and body, computed by the application on every change.
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("approved_hash", sa.String(64)),
        _fk("marketing_content", "approved_by_id", "users.id", "SET NULL"),
        sa.Column("approved_at", sa.DateTime(timezone=True)),
        sa.Column("review_note", sa.String(1000)),
        sa.Column("scheduled_for", sa.DateTime(timezone=True)),
        sa.Column("published_at", sa.DateTime(timezone=True)),
        sa.Column("published_url", sa.String(2048)),
        sa.Column("agent_name", sa.String(80)),
        _fk("marketing_content", "task_id", "tasks.id", "SET NULL"),
        _fk("marketing_content", "created_by_id", "users.id", "SET NULL"),
        _ts("created_at"),
        _ts("updated_at"),
        sa.CheckConstraint(f"channel IN ({channel_list})", name="ck_marketing_content_channel"),
        sa.CheckConstraint("content_hash ~ '^[0-9a-f]{64}$'", name="ck_marketing_content_hash"),
        # An approval only counts for the exact content that was approved.
        sa.CheckConstraint(
            "status NOT IN ('approved', 'scheduled', 'published') OR "
            "(approved_hash = content_hash AND approved_at IS NOT NULL)",
            name="ck_marketing_content_approval",
        ),
        sa.CheckConstraint(
            "status <> 'scheduled' OR scheduled_for IS NOT NULL",
            name="ck_marketing_content_scheduled",
        ),
        sa.CheckConstraint(
            "(status = 'published') = (published_at IS NOT NULL)",
            name="ck_marketing_content_published",
        ),
    )
    op.create_index(
        "ix_marketing_content_org_status", "marketing_content", ["organization_id", "status"]
    )
    op.create_index(
        "ix_marketing_content_org_schedule",
        "marketing_content",
        ["organization_id", "scheduled_for"],
    )

    op.create_table(
        "marketing_results",
        _pk(),
        _org("marketing_results"),
        _fk("marketing_results", "content_id", "marketing_content.id", "RESTRICT", nullable=False),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("impressions", sa.BigInteger()),
        sa.Column("clicks", sa.BigInteger()),
        sa.Column("conversions", sa.BigInteger()),
        sa.Column("spend_minor", sa.BigInteger()),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("source", sa.String(200), nullable=False),
        sa.Column("note", sa.String(1000), nullable=False, server_default=""),
        _fk("marketing_results", "created_by_id", "users.id", "SET NULL"),
        _ts("created_at"),
        sa.CheckConstraint("period_end >= period_start", name="ck_marketing_results_period"),
        sa.CheckConstraint(
            "COALESCE(impressions, 0) >= 0 AND COALESCE(clicks, 0) >= 0 "
            "AND COALESCE(conversions, 0) >= 0 AND COALESCE(spend_minor, 0) >= 0",
            name="ck_marketing_results_non_negative",
        ),
        sa.CheckConstraint(
            "impressions IS NOT NULL OR clicks IS NOT NULL OR conversions IS NOT NULL "
            "OR spend_minor IS NOT NULL",
            name="ck_marketing_results_something",
        ),
        sa.CheckConstraint("currency ~ '^[A-Z]{3}$'", name="ck_marketing_results_currency"),
    )
    op.create_index("ix_marketing_results_content", "marketing_results", ["content_id"])

    op.execute(
        "GRANT SELECT, INSERT, UPDATE, DELETE ON marketing_campaigns, marketing_content "
        f"TO {APP_ROLE}"
    )
    # Results are corrected by deleting and re-entering (admin), never edited in place.
    op.execute(f"GRANT SELECT, INSERT, DELETE ON marketing_results TO {APP_ROLE}")

    for table in ("marketing_campaigns", "marketing_content", "marketing_results"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY {table}_select ON {table} FOR SELECT TO {APP_ROLE} USING ({TENANT})")
        op.execute(f"CREATE POLICY {table}_insert ON {table} FOR INSERT TO {APP_ROLE} WITH CHECK ({MEMBER})")
        op.execute(f"CREATE POLICY {table}_delete ON {table} FOR DELETE TO {APP_ROLE} USING ({ADMIN})")
    for table in ("marketing_campaigns", "marketing_content"):
        op.execute(
            f"CREATE POLICY {table}_update ON {table} FOR UPDATE TO {APP_ROLE} "
            f"USING ({MEMBER}) WITH CHECK ({MEMBER})"
        )
    # Published content is a record of what went out: only admins may change it afterwards.
    # (WITH CHECK true: members may still move approved content to published.)
    op.execute(
        "CREATE POLICY marketing_content_published ON marketing_content AS RESTRICTIVE "
        f"FOR UPDATE TO {APP_ROLE} USING (status <> 'published' OR ({ADMIN})) WITH CHECK (true)"
    )


def downgrade() -> None:
    for table in ("marketing_results", "marketing_content", "marketing_campaigns"):
        op.drop_table(table)
    for name in reversed(ENUMS):
        postgresql.ENUM(name=name).drop(op.get_bind(), checkfirst=True)
