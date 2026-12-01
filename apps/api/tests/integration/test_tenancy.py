"""Tenant isolation and RBAC: through the API and directly at the database (RLS)."""

from collections.abc import Iterator
from typing import Any

import psycopg
import pytest
from psycopg import errors as pg_errors

from tests.conftest import sync_dsn
from tests.integration.helpers import add_member, create_org, register

pytestmark = pytest.mark.integration


@pytest.fixture
def tenants(make_api: Any) -> dict[str, Any]:
    """Two independent tenants: Alice owns Acme, Bob owns Globex."""
    alice, bob = make_api(), make_api()
    alice_user = register(alice, "alice@example.com", full_name="Alice")
    bob_user = register(bob, "bob@example.org", full_name="Bob")
    acme = create_org(alice, "Acme")
    globex = create_org(bob, "Globex")
    return {
        "alice": alice,
        "bob": bob,
        "alice_user": alice_user,
        "bob_user": bob_user,
        "acme": acme,
        "globex": globex,
    }


# --- API-level isolation ------------------------------------------------------


def test_creator_becomes_owner_and_sees_only_own_orgs(tenants: dict[str, Any]) -> None:
    alice = tenants["alice"]
    assert tenants["acme"]["role"] == "owner"
    assert tenants["acme"]["slug"] == "acme"

    orgs = alice.get("/api/v1/organizations").json()
    assert [o["name"] for o in orgs] == ["Acme"]
    me = alice.get("/api/v1/users/me").json()
    assert [m["organization"]["name"] for m in me["memberships"]] == ["Acme"]


@pytest.mark.parametrize(
    ("method", "path_template", "body"),
    [
        ("GET", "/api/v1/organizations/{id}", None),
        ("GET", "/api/v1/organizations/{id}/members", None),
        ("PATCH", "/api/v1/organizations/{id}", {"name": "Pwned"}),
    ],
)
def test_cross_tenant_access_returns_404(
    tenants: dict[str, Any], method: str, path_template: str, body: dict[str, str] | None
) -> None:
    bob, acme = tenants["bob"], tenants["acme"]
    response = bob.request(method, path_template.format(id=acme["id"]), json=body)
    assert response.status_code == 404, response.text
    # Not leaked by error text either.
    assert "Acme" not in response.text


def test_cross_tenant_audit_log_access_denied(tenants: dict[str, Any]) -> None:
    bob, acme = tenants["bob"], tenants["acme"]
    response = bob.get("/api/v1/audit-logs", headers={"X-Organization-ID": acme["id"]})
    assert response.status_code == 404


def test_org_rename_unchanged_after_cross_tenant_attempt(tenants: dict[str, Any]) -> None:
    tenants["bob"].patch(f"/api/v1/organizations/{tenants['acme']['id']}", json={"name": "Pwned"})
    org = tenants["alice"].get(f"/api/v1/organizations/{tenants['acme']['id']}").json()
    assert org["name"] == "Acme"


def test_rbac_member_reads_but_cannot_administer(tenants: dict[str, Any], db: Any) -> None:
    bob, acme = tenants["bob"], tenants["acme"]
    add_member(db, organization_id=acme["id"], user_id=tenants["bob_user"]["id"], role="member")

    assert bob.get(f"/api/v1/organizations/{acme['id']}").json()["role"] == "member"
    members = bob.get(f"/api/v1/organizations/{acme['id']}/members").json()
    assert {m["email"] for m in members} == {"alice@example.com", "bob@example.org"}

    rename = bob.patch(f"/api/v1/organizations/{acme['id']}", json={"name": "Nope"})
    assert rename.status_code == 403
    audit = bob.get("/api/v1/audit-logs", headers={"X-Organization-ID": acme["id"]})
    assert audit.status_code == 403


def test_admin_can_rename_and_change_is_audited(tenants: dict[str, Any], db: Any) -> None:
    bob, alice, acme = tenants["bob"], tenants["alice"], tenants["acme"]
    add_member(db, organization_id=acme["id"], user_id=tenants["bob_user"]["id"], role="admin")

    renamed = bob.patch(f"/api/v1/organizations/{acme['id']}", json={"name": "Acme Holdings"})
    assert renamed.status_code == 200, renamed.text
    assert renamed.json()["name"] == "Acme Holdings"

    page = alice.get("/api/v1/audit-logs", headers={"X-Organization-ID": acme["id"]}).json()
    latest = page["items"][0]
    assert latest["action"] == "organization.updated"
    assert latest["actor"]["email"] == "bob@example.org"
    assert latest["metadata"]["changes"]["name"] == {"from": "Acme", "to": "Acme Holdings"}
    # Bob's own org's events never appear in Acme's log.
    assert all(item["resource_id"] != tenants["globex"]["id"] for item in page["items"])


def test_slugs_are_unique_and_explicit_conflicts_rejected(tenants: dict[str, Any]) -> None:
    alice = tenants["alice"]
    second = create_org(alice, "Acme")
    assert second["slug"].startswith("acme-")
    assert second["slug"] != "acme"

    clash = alice.post("/api/v1/organizations", json={"name": "Other", "slug": "globex"})
    assert clash.status_code == 409


def test_audit_log_pagination(tenants: dict[str, Any]) -> None:
    alice, acme = tenants["alice"], tenants["acme"]
    for i in range(3):
        alice.patch(f"/api/v1/organizations/{acme['id']}", json={"name": f"Acme {i}"})
    headers = {"X-Organization-ID": acme["id"]}

    first = alice.get("/api/v1/audit-logs?limit=2", headers=headers).json()
    assert len(first["items"]) == 2
    assert first["next_cursor"]
    second = alice.get(
        f"/api/v1/audit-logs?limit=2&cursor={first['next_cursor']}", headers=headers
    ).json()
    seen = [i["id"] for i in first["items"] + second["items"]]
    assert len(seen) == len(set(seen)) == 4  # 3 renames + creation, no duplicates
    assert second["next_cursor"] is None

    bad = alice.get("/api/v1/audit-logs?cursor=@@@", headers=headers)
    assert bad.status_code == 400


def test_missing_or_malformed_org_header(tenants: dict[str, Any]) -> None:
    alice = tenants["alice"]
    assert alice.get("/api/v1/audit-logs").status_code == 404
    malformed = alice.get("/api/v1/audit-logs", headers={"X-Organization-ID": "not-a-uuid"})
    assert malformed.status_code == 404


# --- Database-level isolation (defence in depth) ----------------------------


@pytest.fixture
def as_app_role(migrated_database: str) -> Iterator[Any]:
    """Connection that behaves exactly like a tenant request transaction."""

    def connect(user_id: str | None) -> psycopg.Connection[Any]:
        # autocommit: SET ROLE must be session-level. Inside a transaction, a rollback
        # after an expected error would silently restore the superuser role.
        conn = psycopg.connect(sync_dsn(migrated_database), autocommit=True, connect_timeout=10)
        conn.execute("SET ROLE nexus_app")
        if user_id:
            conn.execute("SELECT set_config('app.user_id', %s, false)", (user_id,))
        return conn

    opened: list[psycopg.Connection[Any]] = []

    def factory(user_id: str | None) -> psycopg.Connection[Any]:
        conn = connect(user_id)
        opened.append(conn)
        return conn

    yield factory
    for conn in opened:
        conn.close()


def _count(conn: psycopg.Connection[Any], table: str) -> int:
    row = conn.execute(f"SELECT count(*) FROM {table}").fetchone()
    assert row is not None
    return int(row[0])


def test_rls_scopes_every_tenant_table(tenants: dict[str, Any], as_app_role: Any) -> None:
    bob = as_app_role(tenants["bob_user"]["id"])
    assert [r[0] for r in bob.execute("SELECT name FROM organizations")] == ["Globex"]
    assert _count(bob, "memberships") == 1
    assert [r[0] for r in bob.execute("SELECT email FROM users")] == ["bob@example.org"]

    # Even an explicit filter for another tenant's id returns nothing.
    acme_id = tenants["acme"]["id"]
    assert bob.execute("SELECT 1 FROM organizations WHERE id = %s", (acme_id,)).fetchone() is None


def test_rls_without_user_context_sees_nothing(tenants: dict[str, Any], as_app_role: Any) -> None:
    anonymous = as_app_role(None)
    for table in ("organizations", "memberships", "users", "audit_logs"):
        assert _count(anonymous, table) == 0, table


def test_rls_blocks_cross_tenant_writes(tenants: dict[str, Any], as_app_role: Any) -> None:
    bob = as_app_role(tenants["bob_user"]["id"])
    acme_id = tenants["acme"]["id"]

    updated = bob.execute("UPDATE organizations SET name = 'Pwned' WHERE id = %s", (acme_id,))
    assert updated.rowcount == 0

    with pytest.raises(pg_errors.InsufficientPrivilege):
        # Self-granting ownership of someone else's organization.
        bob.execute(
            "INSERT INTO memberships (organization_id, user_id, role) VALUES (%s, %s, 'owner')",
            (acme_id, tenants["bob_user"]["id"]),
        )


def test_audit_log_is_append_only_for_app_role(tenants: dict[str, Any], as_app_role: Any) -> None:
    alice = as_app_role(tenants["alice_user"]["id"])
    with pytest.raises(pg_errors.InsufficientPrivilege):
        alice.execute("UPDATE audit_logs SET action = 'tampered'")
    with pytest.raises(pg_errors.InsufficientPrivilege):
        alice.execute("DELETE FROM audit_logs")
    assert alice.execute("SELECT current_user").fetchone() == ("nexus_app",)


def test_app_role_cannot_read_credentials_or_sessions(
    tenants: dict[str, Any], as_app_role: Any
) -> None:
    alice = as_app_role(tenants["alice_user"]["id"])
    for table in ("auth_sessions", "auth_refresh_tokens"):
        with pytest.raises(pg_errors.InsufficientPrivilege):
            alice.execute(f"SELECT * FROM {table}")
    assert alice.execute("SELECT current_user").fetchone() == ("nexus_app",)
