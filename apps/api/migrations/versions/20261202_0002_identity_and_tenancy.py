"""Identity, organizations, sessions, audit log, and row-level security.

Tenant isolation model
----------------------
* ``nexus_app`` is a NOLOGIN role. Every tenant-scoped request transaction runs
  ``SET LOCAL ROLE nexus_app`` and sets ``app.user_id`` / ``app.org_id``. RLS
  policies below apply to that role, so even a buggy query cannot read another
  organization's rows.
* The connecting role (table owner) is used only by the narrow "system" path:
  sign-in, session validation and migrations. It is granted membership in
  ``nexus_app`` so it can switch into it.
* SECURITY DEFINER helpers read memberships without recursing into RLS.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-02
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

APP_ROLE = "nexus_app"


def _timestamps(*, updated: bool = True) -> list[sa.Column[object]]:
    cols: list[sa.Column[object]] = [
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        )
    ]
    if updated:
        cols.append(
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            )
        )
    return cols


def _uuid_pk() -> sa.Column[object]:
    return sa.Column(
        "id", sa.Uuid(), primary_key=True, server_default=sa.text("gen_random_uuid()")
    )


def upgrade() -> None:
    membership_role = postgresql.ENUM(
        "owner", "admin", "member", "viewer", name="membership_role", create_type=False
    )
    membership_role.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "users",
        _uuid_pk(),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(200), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("last_login_at", sa.DateTime(timezone=True)),
        *_timestamps(),
        sa.UniqueConstraint("email", name="uq_users_email"),
        sa.CheckConstraint("email = lower(email)", name="ck_users_email_lowercase"),
    )

    op.create_table(
        "organizations",
        _uuid_pk(),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("slug", sa.String(63), nullable=False),
        sa.Column(
            "created_by_id",
            sa.Uuid(),
            sa.ForeignKey(
                "users.id", ondelete="SET NULL", name="fk_organizations_created_by_id_users"
            ),
        ),
        *_timestamps(),
        sa.UniqueConstraint("slug", name="uq_organizations_slug"),
        sa.CheckConstraint("slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'", name="ck_organizations_slug_format"),
    )

    op.create_table(
        "memberships",
        _uuid_pk(),
        sa.Column(
            "organization_id",
            sa.Uuid(),
            sa.ForeignKey(
                "organizations.id",
                ondelete="CASCADE",
                name="fk_memberships_organization_id_organizations",
            ),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE", name="fk_memberships_user_id_users"),
            nullable=False,
        ),
        sa.Column("role", membership_role, nullable=False),
        *_timestamps(),
        sa.UniqueConstraint(
            "organization_id", "user_id", name="uq_memberships_organization_id"
        ),
    )
    op.create_index("ix_memberships_user_id", "memberships", ["user_id"])

    op.create_table(
        "auth_sessions",
        _uuid_pk(),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE", name="fk_auth_sessions_user_id_users"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.Column("revoked_reason", sa.String(50)),
        sa.Column("last_used_at", sa.DateTime(timezone=True)),
        sa.Column("user_agent", sa.String(512)),
        sa.Column("ip_address", sa.String(64)),
        *_timestamps(updated=False),
    )
    op.create_index("ix_auth_sessions_user_id", "auth_sessions", ["user_id"])

    op.create_table(
        "auth_refresh_tokens",
        _uuid_pk(),
        sa.Column(
            "session_id",
            sa.Uuid(),
            sa.ForeignKey(
                "auth_sessions.id",
                ondelete="CASCADE",
                name="fk_auth_refresh_tokens_session_id_auth_sessions",
            ),
            nullable=False,
        ),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True)),
        *_timestamps(updated=False),
        sa.UniqueConstraint("token_hash", name="uq_auth_refresh_tokens_token_hash"),
    )
    op.create_index("ix_auth_refresh_tokens_session_id", "auth_refresh_tokens", ["session_id"])

    op.create_table(
        "audit_logs",
        _uuid_pk(),
        sa.Column(
            "organization_id",
            sa.Uuid(),
            sa.ForeignKey(
                "organizations.id",
                ondelete="CASCADE",
                name="fk_audit_logs_organization_id_organizations",
            ),
        ),
        sa.Column(
            "actor_user_id",
            sa.Uuid(),
            sa.ForeignKey(
                "users.id", ondelete="SET NULL", name="fk_audit_logs_actor_user_id_users"
            ),
        ),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("resource_type", sa.String(50)),
        sa.Column("resource_id", sa.String(64)),
        sa.Column(
            "metadata",
            postgresql.JSONB(),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("ip_address", sa.String(64)),
        sa.Column("user_agent", sa.String(512)),
        sa.Column("request_id", sa.String(128)),
        *_timestamps(updated=False),
    )
    op.create_index(
        "ix_audit_logs_org_created", "audit_logs", ["organization_id", "created_at", "id"]
    )

    _create_app_role_and_grants()
    _create_helper_functions()
    _create_policies()


def _create_app_role_and_grants() -> None:
    op.execute(
        f"""
        DO $$ BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{APP_ROLE}') THEN
                CREATE ROLE {APP_ROLE} NOLOGIN;
            END IF;
        END $$;
        """
    )
    # Let the connecting (owner) role switch into the app role per transaction.
    op.execute(f"GRANT {APP_ROLE} TO CURRENT_USER")
    op.execute(f"GRANT USAGE ON SCHEMA public TO {APP_ROLE}")
    op.execute(f"GRANT SELECT ON users TO {APP_ROLE}")
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON organizations, memberships TO {APP_ROLE}")
    # Append-only: no UPDATE/DELETE on the audit log.
    op.execute(f"GRANT SELECT, INSERT ON audit_logs TO {APP_ROLE}")
    # auth_sessions / auth_refresh_tokens: intentionally no grants (system path only).


def _create_helper_functions() -> None:
    op.execute(
        """
        CREATE FUNCTION app_current_user_id() RETURNS uuid
        LANGUAGE sql STABLE AS
        $$ SELECT NULLIF(current_setting('app.user_id', true), '')::uuid $$;

        CREATE FUNCTION app_current_org_id() RETURNS uuid
        LANGUAGE sql STABLE AS
        $$ SELECT NULLIF(current_setting('app.org_id', true), '')::uuid $$;

        CREATE FUNCTION app_role_rank(r membership_role) RETURNS integer
        LANGUAGE sql IMMUTABLE AS
        $$ SELECT CASE r WHEN 'owner' THEN 4 WHEN 'admin' THEN 3 WHEN 'member' THEN 2 ELSE 1 END $$;

        CREATE FUNCTION app_user_org_ids() RETURNS SETOF uuid
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, public AS
        $$ SELECT organization_id FROM public.memberships
           WHERE user_id = public.app_current_user_id() $$;

        CREATE FUNCTION app_has_org_role(org uuid, min_role membership_role) RETURNS boolean
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, public AS
        $$ SELECT EXISTS (
             SELECT 1 FROM public.memberships m
             WHERE m.organization_id = org
               AND m.user_id = public.app_current_user_id()
               AND public.app_role_rank(m.role) >= public.app_role_rank(min_role)) $$;

        CREATE FUNCTION app_org_has_members(org uuid) RETURNS boolean
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, public AS
        $$ SELECT EXISTS (SELECT 1 FROM public.memberships WHERE organization_id = org) $$;
        """
    )
    for fn in (
        "app_user_org_ids()",
        "app_has_org_role(uuid, membership_role)",
        "app_org_has_members(uuid)",
    ):
        op.execute(f"REVOKE ALL ON FUNCTION {fn} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION {fn} TO {APP_ROLE}")


def _create_policies() -> None:
    for table in ("users", "organizations", "memberships", "audit_logs"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")

    op.execute(
        f"""
        -- users: yourself, and people who share an organization with you.
        CREATE POLICY users_select ON users FOR SELECT TO {APP_ROLE}
            USING (id = app_current_user_id()
                   OR EXISTS (SELECT 1 FROM memberships m
                              WHERE m.user_id = users.id
                                AND m.organization_id IN (SELECT app_user_org_ids())));

        -- organizations: members see their orgs; a creator sees a new org until it has members.
        CREATE POLICY organizations_select ON organizations FOR SELECT TO {APP_ROLE}
            USING (id IN (SELECT app_user_org_ids())
                   OR (created_by_id = app_current_user_id() AND NOT app_org_has_members(id)));
        CREATE POLICY organizations_insert ON organizations FOR INSERT TO {APP_ROLE}
            WITH CHECK (created_by_id = app_current_user_id());
        CREATE POLICY organizations_update ON organizations FOR UPDATE TO {APP_ROLE}
            USING (app_has_org_role(id, 'admin'))
            WITH CHECK (app_has_org_role(id, 'admin'));
        CREATE POLICY organizations_delete ON organizations FOR DELETE TO {APP_ROLE}
            USING (app_has_org_role(id, 'owner'));

        -- memberships
        CREATE POLICY memberships_select ON memberships FOR SELECT TO {APP_ROLE}
            USING (organization_id IN (SELECT app_user_org_ids()));
        CREATE POLICY memberships_insert ON memberships FOR INSERT TO {APP_ROLE}
            WITH CHECK (
                (app_has_org_role(organization_id, 'admin')
                 AND (role <> 'owner' OR app_has_org_role(organization_id, 'owner')))
                OR (user_id = app_current_user_id()
                    AND role = 'owner'
                    AND NOT app_org_has_members(organization_id)
                    AND EXISTS (SELECT 1 FROM organizations o
                                WHERE o.id = organization_id
                                  AND o.created_by_id = app_current_user_id())));
        CREATE POLICY memberships_update ON memberships FOR UPDATE TO {APP_ROLE}
            USING (app_has_org_role(organization_id, 'admin'))
            WITH CHECK (app_has_org_role(organization_id, 'admin')
                        AND (role <> 'owner' OR app_has_org_role(organization_id, 'owner')));
        CREATE POLICY memberships_delete ON memberships FOR DELETE TO {APP_ROLE}
            USING (app_has_org_role(organization_id, 'admin') OR user_id = app_current_user_id());

        -- audit_logs: admins read their org's log; anyone records their own actions.
        CREATE POLICY audit_logs_select ON audit_logs FOR SELECT TO {APP_ROLE}
            USING (organization_id IS NOT NULL AND app_has_org_role(organization_id, 'admin'));
        CREATE POLICY audit_logs_insert ON audit_logs FOR INSERT TO {APP_ROLE}
            WITH CHECK (actor_user_id = app_current_user_id()
                        AND (organization_id IS NULL
                             OR organization_id IN (SELECT app_user_org_ids())));
        """
    )


def downgrade() -> None:
    # The nexus_app role is cluster-wide and may be used by other databases
    # (e.g. the test database), so it is intentionally not dropped.
    op.drop_table("audit_logs")
    op.drop_table("auth_refresh_tokens")
    op.drop_table("auth_sessions")
    op.drop_table("memberships")
    op.drop_table("organizations")
    op.drop_table("users")
    op.execute(
        """
        DROP FUNCTION IF EXISTS app_org_has_members(uuid);
        DROP FUNCTION IF EXISTS app_has_org_role(uuid, membership_role);
        DROP FUNCTION IF EXISTS app_user_org_ids();
        DROP FUNCTION IF EXISTS app_role_rank(membership_role);
        DROP FUNCTION IF EXISTS app_current_org_id();
        DROP FUNCTION IF EXISTS app_current_user_id();
        """
    )
    postgresql.ENUM(name="membership_role").drop(op.get_bind(), checkfirst=True)
