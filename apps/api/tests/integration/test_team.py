"""Team management (invitations, roles, removal) and execution insights."""

from typing import Any

import pytest

from app.core.config import Settings
from tests.integration.helpers import add_member, create_org, register
from tests.integration.test_runtime import ScriptedProvider, answer, run_worker_once

pytestmark = pytest.mark.integration


@pytest.fixture
def team(make_api: Any) -> dict[str, Any]:
    # A configured (scripted) provider so tasks can be submitted; nothing calls Claude.
    owner = make_api(model_provider=ScriptedProvider([]))
    owner_user = register(owner, "owner@example.com", full_name="Olive Owner")
    org = create_org(owner, "Acme")
    return {"owner": owner, "owner_user": owner_user, "org": org}


def _invite(api: Any, org_id: str, email: str, role: str = "member") -> Any:
    return api.post(
        f"/api/v1/organizations/{org_id}/invitations", json={"email": email, "role": role}
    )


def _token(invite_url: str) -> str:
    return invite_url.rsplit("/", 1)[1]


def _members(api: Any, org_id: str) -> dict[str, str]:
    response = api.get(f"/api/v1/organizations/{org_id}/members")
    assert response.status_code == 200, response.text
    return {m["email"]: m["role"] for m in response.json()}


def test_invitation_lifecycle(team: dict[str, Any], make_api: Any, db: Any) -> None:
    owner, org_id = team["owner"], team["org"]["id"]
    created = _invite(owner, org_id, "Bea@Example.com", "admin")
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["email"] == "bea@example.com"
    assert body["status"] == "pending"
    assert body["invite_url"].startswith("http://localhost:3000/invite/")
    token = _token(body["invite_url"])

    # Only the hash is stored.
    stored = db.execute("SELECT token_hash FROM invitations").fetchone()[0]
    assert token not in stored
    assert len(stored) == 64
    # The listing never re-exposes the link.
    listing = owner.get(f"/api/v1/organizations/{org_id}/invitations").json()
    assert len(listing) == 1
    assert "invite_url" not in listing[0]

    # Someone else signed in cannot accept it.
    mallory = make_api()
    register(mallory, "mallory@example.com")
    preview = mallory.post("/api/v1/invitations/preview", json={"token": token}).json()
    assert preview["organization_name"] == "Acme"
    assert preview["email_matches"] is False
    assert mallory.post("/api/v1/invitations/accept", json={"token": token}).status_code == 403

    bea = make_api()
    register(bea, "bea@example.com", full_name="Bea")
    accepted = bea.post("/api/v1/invitations/accept", json={"token": token})
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["organization_id"] == org_id
    assert _members(owner, org_id)["bea@example.com"] == "admin"
    assert bea.get(f"/api/v1/organizations/{org_id}").status_code == 200

    # Single use.
    assert bea.post("/api/v1/invitations/accept", json={"token": token}).status_code == 404
    statuses = [
        i["status"] for i in owner.get(f"/api/v1/organizations/{org_id}/invitations").json()
    ]
    assert statuses == ["accepted"]

    actions = {row[0] for row in db.execute("SELECT action FROM audit_logs").fetchall()}
    assert {"member.invited", "member.joined"} <= actions


def test_invitation_rules(team: dict[str, Any], make_api: Any, db: Any) -> None:
    owner, org_id = team["owner"], team["org"]["id"]
    assert _invite(owner, org_id, "x@example.com", "owner").status_code == 403
    assert _invite(owner, org_id, "owner@example.com").status_code == 409

    # Revoked and expired links stop working.
    revoked = _invite(owner, org_id, "rev@example.com").json()
    assert (
        owner.delete(f"/api/v1/organizations/{org_id}/invitations/{revoked['id']}").status_code
        == 204
    )
    rev = make_api()
    register(rev, "rev@example.com")
    assert (
        rev.post(
            "/api/v1/invitations/accept", json={"token": _token(revoked["invite_url"])}
        ).status_code
        == 404
    )

    expired = _invite(owner, org_id, "late@example.com").json()
    db.execute(
        "UPDATE invitations SET expires_at = now() - interval '1 minute' WHERE id = %s",
        (expired["id"],),
    )
    late = make_api()
    register(late, "late@example.com")
    assert (
        late.post(
            "/api/v1/invitations/accept", json={"token": _token(expired["invite_url"])}
        ).status_code
        == 404
    )

    # Members cannot invite or see invitations; outsiders cannot either.
    member = make_api()
    member_user = register(member, "member@example.com")
    add_member(db, organization_id=org_id, user_id=member_user["id"], role="member")
    assert _invite(member, org_id, "y@example.com").status_code == 403
    assert member.get(f"/api/v1/organizations/{org_id}/invitations").status_code == 403
    outsider = make_api()
    register(outsider, "out@example.com")
    assert _invite(outsider, org_id, "z@example.com").status_code == 404


def test_role_changes_and_owner_protection(team: dict[str, Any], make_api: Any, db: Any) -> None:
    owner, org_id, owner_id = team["owner"], team["org"]["id"], team["owner_user"]["id"]
    admin = make_api()
    admin_user = register(admin, "admin@example.com")
    add_member(db, organization_id=org_id, user_id=admin_user["id"], role="admin")
    member = make_api()
    member_user = register(member, "member@example.com")
    add_member(db, organization_id=org_id, user_id=member_user["id"], role="member")
    url = f"/api/v1/organizations/{org_id}/members"

    # Admins manage non-owners but cannot touch owners or grant ownership.
    assert admin.patch(f"{url}/{member_user['id']}", json={"role": "viewer"}).status_code == 204
    assert admin.patch(f"{url}/{member_user['id']}", json={"role": "owner"}).status_code == 403
    assert admin.patch(f"{url}/{owner_id}", json={"role": "member"}).status_code == 403
    assert admin.delete(f"{url}/{owner_id}").status_code == 403
    # Members cannot change roles.
    assert member.patch(f"{url}/{admin_user['id']}", json={"role": "viewer"}).status_code == 403

    # The last owner cannot step down or leave.
    assert owner.patch(f"{url}/{owner_id}", json={"role": "admin"}).status_code == 409
    assert owner.delete(f"{url}/{owner_id}").status_code == 409
    # With a second owner, they can.
    assert owner.patch(f"{url}/{admin_user['id']}", json={"role": "owner"}).status_code == 204
    assert owner.patch(f"{url}/{owner_id}", json={"role": "admin"}).status_code == 204
    roles = _members(admin, org_id)
    assert roles == {
        "owner@example.com": "admin",
        "admin@example.com": "owner",
        "member@example.com": "viewer",
    }

    # Removal, and leaving voluntarily.
    assert member.delete(f"{url}/{member_user['id']}").status_code == 204
    assert member.get(f"/api/v1/organizations/{org_id}").status_code == 404
    assert admin.delete(f"{url}/{owner_id}").status_code == 204
    assert set(_members(admin, org_id)) == {"admin@example.com"}

    actions = [
        row[0] for row in db.execute("SELECT action FROM audit_logs ORDER BY created_at").fetchall()
    ]
    assert "member.role_changed" in actions
    assert "member.left" in actions
    assert "member.removed" in actions


def test_activity_and_usage_reflect_recorded_runs(
    team: dict[str, Any], make_api: Any, api_settings: Settings, db: Any
) -> None:
    owner, org_id = team["owner"], team["org"]["id"]
    owner.headers["X-Organization-ID"] = org_id

    empty = owner.get("/api/v1/activity/stats").json()
    assert empty["runs"] == 0
    assert empty["success_rate"] is None
    assert empty["by_agent"] == []
    usage = owner.get("/api/v1/usage?days=7").json()
    assert usage["input_tokens"] == 0
    assert usage["estimated_cost_usd"] == 0
    assert len(usage["by_day"]) == 8  # every day in the window, zero-filled

    created = owner.post(
        "/api/v1/agents",
        json={
            "name": "Analyst",
            "config": {
                "instructions": "Answer questions about the business.",
                "model_id": "claude-opus-5-5",
                "effort": "low",
            },
        },
    )
    assert created.status_code == 201, created.text
    agent = created.json()
    submitted = owner.post(
        "/api/v1/tasks", json={"input": "Summarize the week.", "agent_id": agent["id"]}
    )
    assert submitted.status_code == 202, submitted.text
    assert (
        run_worker_once(api_settings, ScriptedProvider([answer("Done.", tokens=1000)]))
        == "succeeded"
    )

    stats = owner.get("/api/v1/activity/stats").json()
    assert stats["runs"] == 1
    assert stats["succeeded"] == 1
    assert stats["success_rate"] == 1.0
    assert stats["by_agent"][0]["agent_name"] == "Analyst"
    assert stats["input_tokens"] == 1000
    assert stats["output_tokens"] == 100

    usage = owner.get("/api/v1/usage?days=7").json()
    assert usage["input_tokens"] == 1000
    assert usage["output_tokens"] == 100
    assert usage["by_model"][0]["key"] == "claude-opus-5-5"
    assert usage["estimated_cost_usd"] > 0
    assert sum(d["input_tokens"] for d in usage["by_day"]) == 1000

    # Another organization sees none of it.
    other = make_api()
    register(other, "other@example.com")
    other_org = create_org(other, "Other")
    other.headers["X-Organization-ID"] = other_org["id"]
    assert other.get("/api/v1/activity/stats").json()["runs"] == 0
    assert other.get("/api/v1/usage").json()["input_tokens"] == 0
    # And cannot read Acme's by naming it.
    other.headers["X-Organization-ID"] = org_id
    assert other.get("/api/v1/usage").status_code == 404
