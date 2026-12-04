"""Two-factor sign-in with an authenticator app.

* ``users.mfa_enabled_at``: set while two-factor sign-in is on (shown to the user).
* ``user_mfa``: the encrypted authenticator secret, the last accepted time step (no replays)
  and SHA-256 hashes of single-use recovery codes. Like sessions and link tokens, the
  application role has no grants: only the system path reads it.
* ``user_tokens`` gains the ``mfa_login`` purpose: the short-lived challenge between the
  password and the code.

Revision ID: 0017
Revises: 0016
Create Date: 2026-12-13
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0017"
down_revision: str | None = "0016"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_NAME = "ck_user_tokens_ck_user_tokens_purpose"


def upgrade() -> None:
    op.add_column("users", sa.Column("mfa_enabled_at", sa.DateTime(timezone=True)))
    op.create_table(
        "user_mfa",
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE", name="fk_user_mfa_user_id_users"),
            primary_key=True,
        ),
        sa.Column("secret_encrypted", sa.Text(), nullable=False),
        sa.Column("enabled_at", sa.DateTime(timezone=True)),
        sa.Column("last_step", sa.BigInteger()),
        sa.Column(
            "recovery_code_hashes",
            postgresql.JSONB(),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    # 0015 created this check with a doubled prefix; op.f() keeps names exactly as written.
    op.drop_constraint(op.f(OLD_NAME), "user_tokens", type_="check")
    op.create_check_constraint(
        op.f("ck_user_tokens_purpose"),
        "user_tokens",
        "purpose IN ('verify_email', 'reset_password', 'mfa_login')",
    )


def downgrade() -> None:
    op.execute("DELETE FROM user_tokens WHERE purpose = 'mfa_login'")
    op.drop_constraint(op.f("ck_user_tokens_purpose"), "user_tokens", type_="check")
    op.create_check_constraint(
        op.f(OLD_NAME), "user_tokens", "purpose IN ('verify_email', 'reset_password')"
    )
    op.drop_table("user_mfa")
    op.drop_column("users", "mfa_enabled_at")
