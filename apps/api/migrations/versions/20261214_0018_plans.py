"""Plans: ``organizations.plan`` (free, team or business; existing organizations start on free).

Revision ID: 0018
Revises: 0017
Create Date: 2026-12-14
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0018"
down_revision: str | None = "0017"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "organizations",
        sa.Column("plan", sa.String(20), nullable=False, server_default="free"),
    )
    op.create_check_constraint(
        op.f("ck_organizations_plan"), "organizations", "plan IN ('free', 'team', 'business')"
    )


def downgrade() -> None:
    op.drop_constraint(op.f("ck_organizations_plan"), "organizations", type_="check")
    op.drop_column("organizations", "plan")
