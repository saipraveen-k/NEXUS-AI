"""Integrations: Microsoft 365 (Outlook mail and calendar).

``integration_connections`` accepts the ``microsoft_365`` provider.

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-10
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0014"
down_revision: str | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

BEFORE = "('google_workspace', 'slack', 'hubspot', 'quickbooks')"
AFTER = "('google_workspace', 'microsoft_365', 'slack', 'hubspot', 'quickbooks')"


def _provider_check(providers: str) -> None:
    op.drop_constraint(
        "ck_integration_connections_provider", "integration_connections", type_="check"
    )
    op.create_check_constraint(
        "ck_integration_connections_provider",
        "integration_connections",
        f"provider IN {providers}",
    )


def upgrade() -> None:
    _provider_check(AFTER)


def downgrade() -> None:
    op.execute("DELETE FROM integration_connections WHERE provider = 'microsoft_365'")
    _provider_check(BEFORE)
