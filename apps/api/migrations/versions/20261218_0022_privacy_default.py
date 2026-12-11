"""Routing policies protect sensitive tasks by default. Saved policies keep their setting.

Revision ID: 0022
Revises: 0021
"""

from alembic import op

revision: str = "0022"
down_revision: str | None = "0021"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.alter_column(
        "model_routing_policies", "privacy_policy", server_default="protect_sensitive"
    )


def downgrade() -> None:
    op.alter_column("model_routing_policies", "privacy_policy", server_default="standard")
