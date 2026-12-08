"""Signed-in device management and the audit log CSV export."""

import csv
import io
from typing import Any

import pytest

from tests.integration.helpers import DEFAULT_PASSWORD, add_member, create_org, register

pytestmark = pytest.mark.integration

EMAIL = "ada@example.com"


def _sign_in(make_api: Any, agent: str) -> Any:
    client = make_api()
    client.headers["User-Agent"] = agent
    response = client.post(
        "/api/v1/auth/login", json={"email": EMAIL, "password": DEFAULT_PASSWORD}
    )
    assert response.status_code == 200, response.text
    return client


def test_people_see_and_sign_out_their_own_devices(make_api: Any, db: Any) -> None:
    laptop = make_api()
    laptop.headers["User-Agent"] = "Laptop"
    register(laptop, EMAIL)
    phone = _sign_in(make_api, "Phone")
    tablet = _sign_in(make_api, "Tablet")

    listing = laptop.get("/api/v1/auth/sessions")
    assert listing.status_code == 200
    assert listing.headers["Cache-Control"] == "no-store"
    sessions = listing.json()
    assert {s["user_agent"] for s in sessions} == {"Laptop", "Phone", "Tablet"}
    assert [s["user_agent"] for s in sessions if s["current"]] == ["Laptop"]
    assert all("token" not in key for s in sessions for key in s)

    current = next(s for s in sessions if s["current"])
    assert laptop.delete(f"/api/v1/auth/sessions/{current['id']}").status_code == 409
    phone_id = next(s["id"] for s in sessions if s["user_agent"] == "Phone")
    assert laptop.delete(f"/api/v1/auth/sessions/{phone_id}").status_code == 204
    assert phone.get("/api/v1/users/me").status_code == 401  # signed out at once
    assert laptop.delete(f"/api/v1/auth/sessions/{phone_id}").status_code == 404

    # Someone else can't see or end Ada's sessions.
    eve = make_api()
    register(eve, "eve@example.com")
    tablet_id = next(s["id"] for s in sessions if s["user_agent"] == "Tablet")
    assert eve.delete(f"/api/v1/auth/sessions/{tablet_id}").status_code == 404
    assert len(eve.get("/api/v1/auth/sessions").json()) == 1  # only her own
    assert tablet.get("/api/v1/users/me").status_code == 200

    others = laptop.post("/api/v1/auth/sessions/revoke-others")
    assert others.json() == {"sessions_signed_out": 1}
    assert tablet.get("/api/v1/users/me").status_code == 401
    assert laptop.get("/api/v1/users/me").status_code == 200
    actions = {r[0] for r in db.execute("SELECT action FROM audit_logs")}
    assert {"auth.session_revoked", "auth.other_sessions_revoked"} <= actions


def test_admins_export_the_audit_log_as_csv(make_api: Any, db: Any) -> None:
    owner = make_api()
    register(owner, EMAIL, full_name="=HYPERLINK(1)")  # formula-like text stays inert
    org = create_org(owner, "Acme")
    owner.headers["X-Organization-ID"] = org["id"]
    owner.patch(f"/api/v1/organizations/{org['id']}", json={"name": "Acme Ltd"})

    export = owner.get("/api/v1/audit-logs/export")
    assert export.status_code == 200, export.text
    assert export.headers["content-type"].startswith("text/csv")
    assert export.headers["content-disposition"].startswith('attachment; filename="audit-log-')
    assert export.headers["x-export-truncated"] == "false"
    rows = list(csv.DictReader(io.StringIO(export.text)))
    actions = [r["action"] for r in rows]
    assert actions[:2] == ["organization.created", "organization.updated"]
    assert rows[0]["actor_email"] == EMAIL
    assert rows[0]["actor_name"] == "'=HYPERLINK(1)"

    only = owner.get("/api/v1/audit-logs/export", params={"action": "organization.updated"})
    assert [r["action"] for r in csv.DictReader(io.StringIO(only.text))] == ["organization.updated"]
    future = owner.get("/api/v1/audit-logs/export", params={"since": "2999-01-01T00:00:00Z"})
    assert list(csv.DictReader(io.StringIO(future.text))) == []

    exported = db.execute(
        "SELECT metadata FROM audit_logs WHERE action = 'audit.exported' ORDER BY created_at"
    ).fetchall()
    assert len(exported) == 3
    assert exported[0][0]["rows"] == 2

    member = make_api()
    bea = register(member, "bea@example.com")
    add_member(db, organization_id=org["id"], user_id=bea["id"], role="member")
    member.headers["X-Organization-ID"] = org["id"]
    assert member.get("/api/v1/audit-logs/export").status_code == 403
