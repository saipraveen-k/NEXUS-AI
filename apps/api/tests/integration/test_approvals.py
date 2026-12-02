"""Approval gateway end to end, with a real local HTTP receiver for webhooks."""

import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import psycopg
import pytest
from psycopg import errors as pg_errors

from app.core.config import Settings
from app.integrations.webhooks import verify
from tests.conftest import sync_dsn
from tests.integration.helpers import add_member, create_org, register
from tests.integration.test_runtime import ScriptedProvider, answer, call_tool, run_worker_once

pytestmark = pytest.mark.integration


class Receiver:
    def __init__(self) -> None:
        self.requests: list[dict[str, Any]] = []
        self.status = 200
        receiver = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                body = self.rfile.read(int(self.headers["Content-Length"]))
                receiver.requests.append({"headers": dict(self.headers), "body": body})
                self.send_response(receiver.status)
                self.end_headers()
                self.wfile.write(b"ok")

            def log_message(self, *args: Any) -> None:
                return None

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}/hook"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self) -> None:
        self.server.shutdown()


@pytest.fixture
def receiver() -> Iterator[Receiver]:
    r = Receiver()
    yield r
    r.close()


@pytest.fixture
def org(make_api: Any) -> dict[str, Any]:
    api = make_api(model_provider=ScriptedProvider([]), allow_private_webhook_targets=True)
    user = register(api, "approver@example.com", full_name="Avery Approver")
    acme = create_org(api, "Acme")
    api.headers["X-Organization-ID"] = acme["id"]
    agent = api.post(
        "/api/v1/agents",
        json={
            "name": "Messenger",
            "config": {
                "instructions": "Prepare and send updates to the team channel when asked.",
                "model_id": "claude-opus-5-5",
                "effort": "low",
                "tools": ["webhook.send", "drafts.create"],
            },
        },
    ).json()
    return {"api": api, "org": acme, "user": user, "agent": agent}


def _webhook(api: Any, url: str, name: str = "team") -> dict[str, Any]:
    response = api.post("/api/v1/integrations/webhooks", json={"name": name, "url": url})
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def _request_send(org: dict[str, Any], settings: Settings) -> dict[str, Any]:
    api = org["api"]
    task = api.post(
        "/api/v1/tasks",
        json={"input": "Tell the team we launched.", "agent_id": org["agent"]["id"]},
    ).json()
    provider = ScriptedProvider(
        [
            call_tool(
                "webhook__send",
                {"endpoint": "team", "subject": "Launch", "message": "We launched today."},
            ),
            answer("I've asked for approval to send the update."),
        ]
    )
    assert run_worker_once(settings, provider) == "succeeded"
    tool_result = provider.requests[1].messages[-1]["content"][0]
    assert "Submitted for human approval" in tool_result["content"]
    assert tool_result["is_error"] is False
    approvals = api.get("/api/v1/approvals").json()
    assert len(approvals) == 1
    assert approvals[0]["task_id"] == task["id"]
    first: dict[str, Any] = approvals[0]
    return first


def test_external_action_becomes_pending_approval(
    org: dict[str, Any], api_settings: Settings, receiver: Receiver, db: Any
) -> None:
    _webhook(org["api"], receiver.url)
    approval = _request_send(org, api_settings)
    assert approval["status"] == "pending"
    assert approval["level"] == 2
    assert approval["risk"] == "high"
    assert approval["title"] == 'Send "Launch" to webhook team'
    assert approval["payload"] == {
        "endpoint": "team",
        "subject": "Launch",
        "message": "We launched today.",
    }
    assert approval["agent_name"] == "Messenger"
    assert receiver.requests == []  # nothing was sent
    status = db.execute("SELECT status FROM tool_calls WHERE tool_name='webhook.send'").fetchone()
    assert status == ("approval_required",)
    assert org["api"].get("/api/v1/approvals/counts").json() == {"pending": 1}


def test_approving_exact_payload_executes_once_with_signature(
    org: dict[str, Any], api_settings: Settings, receiver: Receiver, db: Any
) -> None:
    api = org["api"]
    created = _webhook(api, receiver.url)
    approval = _request_send(org, api_settings)

    approved = api.post(
        f"/api/v1/approvals/{approval['id']}/approve",
        json={"payload_hash": approval["payload_hash"], "note": "Looks right"},
    )
    assert approved.status_code == 200, approved.text
    body = approved.json()
    assert body["status"] == "executed"
    assert body["decided_by"] == "Avery Approver"
    assert body["execution_result"]["delivered"] is True

    assert len(receiver.requests) == 1
    delivered = receiver.requests[0]
    assert delivered["headers"]["Idempotency-Key"] == approval["id"]
    assert verify(created["secret"], delivered["headers"]["X-Nexus-Signature"], delivered["body"])
    payload = json.loads(delivered["body"])
    assert (payload["subject"], payload["message"]) == ("Launch", "We launched today.")

    # A second approval attempt cannot execute it again.
    again = api.post(
        f"/api/v1/approvals/{approval['id']}/approve",
        json={"payload_hash": approval["payload_hash"]},
    )
    assert again.status_code == 409
    assert len(receiver.requests) == 1
    actions = [r[0] for r in db.execute("SELECT action FROM audit_logs ORDER BY created_at")]
    assert "approval.approved" in actions
    assert "approval.executed" in actions


def test_mismatched_hash_never_executes(
    org: dict[str, Any], api_settings: Settings, receiver: Receiver
) -> None:
    api = org["api"]
    _webhook(api, receiver.url)
    approval = _request_send(org, api_settings)
    response = api.post(
        f"/api/v1/approvals/{approval['id']}/approve", json={"payload_hash": "0" * 64}
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "payload_mismatch"
    assert receiver.requests == []
    assert api.get(f"/api/v1/approvals/{approval['id']}").json()["status"] == "pending"


def test_expired_requests_cannot_be_approved(
    org: dict[str, Any], api_settings: Settings, receiver: Receiver, db: Any
) -> None:
    api = org["api"]
    _webhook(api, receiver.url)
    approval = _request_send(org, api_settings)
    db.execute(
        "UPDATE approvals SET expires_at = now() - interval '1 minute' WHERE id = %s",
        (approval["id"],),
    )
    assert api.get("/api/v1/approvals").json() == []  # not pending anymore
    response = api.post(
        f"/api/v1/approvals/{approval['id']}/approve",
        json={"payload_hash": approval["payload_hash"]},
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "approval_expired"
    assert api.get(f"/api/v1/approvals/{approval['id']}").json()["status"] == "expired"
    assert receiver.requests == []


def test_rejection_is_final(
    org: dict[str, Any], api_settings: Settings, receiver: Receiver
) -> None:
    api = org["api"]
    _webhook(api, receiver.url)
    approval = _request_send(org, api_settings)
    rejected = api.post(f"/api/v1/approvals/{approval['id']}/reject", json={"note": "Not yet"})
    assert rejected.json()["status"] == "rejected"
    later = api.post(
        f"/api/v1/approvals/{approval['id']}/approve",
        json={"payload_hash": approval["payload_hash"]},
    )
    assert later.status_code == 409
    assert receiver.requests == []


def test_failed_delivery_is_recorded(
    org: dict[str, Any], api_settings: Settings, receiver: Receiver
) -> None:
    api = org["api"]
    _webhook(api, receiver.url)
    receiver.status = 500
    approval = _request_send(org, api_settings)
    result = api.post(
        f"/api/v1/approvals/{approval['id']}/approve",
        json={"payload_hash": approval["payload_hash"]},
    ).json()
    assert result["status"] == "failed"
    assert "HTTP 500" in result["execution_error"]


def test_only_admins_decide_and_tenants_are_isolated(
    org: dict[str, Any], api_settings: Settings, receiver: Receiver, make_api: Any, db: Any
) -> None:
    _webhook(org["api"], receiver.url)
    approval = _request_send(org, api_settings)

    member = make_api(model_provider=ScriptedProvider([]))
    member_user = register(member, "member3@example.com")
    add_member(db, organization_id=org["org"]["id"], user_id=member_user["id"], role="member")
    member.headers["X-Organization-ID"] = org["org"]["id"]
    assert member.get("/api/v1/approvals").status_code == 200
    blocked = member.post(
        f"/api/v1/approvals/{approval['id']}/approve",
        json={"payload_hash": approval["payload_hash"]},
    )
    assert blocked.status_code == 403

    rival = make_api(model_provider=ScriptedProvider([]))
    register(rival, "rival3@example.org")
    rival_org = create_org(rival, "Rival")
    rival.headers["X-Organization-ID"] = rival_org["id"]
    assert rival.get("/api/v1/approvals").json() == []
    assert rival.get(f"/api/v1/approvals/{approval['id']}").status_code == 404
    assert (
        rival.post(
            f"/api/v1/approvals/{approval['id']}/approve",
            json={"payload_hash": approval["payload_hash"]},
        ).status_code
        == 404
    )
    assert receiver.requests == []


def test_database_forbids_payload_edits_even_for_admins(
    org: dict[str, Any], api_settings: Settings, receiver: Receiver, migrated_database: str
) -> None:
    _webhook(org["api"], receiver.url)
    approval = _request_send(org, api_settings)
    with psycopg.connect(sync_dsn(migrated_database), autocommit=True) as conn:
        conn.execute("SET ROLE nexus_app")
        conn.execute("SELECT set_config('app.user_id', %s, false)", (org["user"]["id"],))
        conn.execute("SELECT set_config('app.org_id', %s, false)", (org["org"]["id"],))
        with pytest.raises(pg_errors.InsufficientPrivilege):
            conn.execute(
                'UPDATE approvals SET payload = \'{"endpoint":"evil"}\' WHERE id = %s',
                (approval["id"],),
            )
        with pytest.raises(pg_errors.InsufficientPrivilege):
            conn.execute(
                "UPDATE approvals SET payload_hash = %s WHERE id = %s", ("0" * 64, approval["id"])
            )
        with pytest.raises(pg_errors.InsufficientPrivilege):
            conn.execute("DELETE FROM approvals")


def test_level_1_follows_organization_policy(
    org: dict[str, Any], api_settings: Settings, db: Any
) -> None:
    api = org["api"]

    def draft_task() -> None:
        api.post("/api/v1/tasks", json={"input": "Draft a note.", "agent_id": org["agent"]["id"]})
        provider = ScriptedProvider(
            [
                call_tool(
                    "drafts__create", {"kind": "note", "title": "Hello", "body": "Body text"}
                ),
                answer("Done."),
            ]
        )
        assert run_worker_once(api_settings, provider) == "succeeded"

    # Default policy: internal actions need approval.
    draft_task()
    pending = api.get("/api/v1/approvals").json()
    assert [(a["tool_name"], a["level"], a["risk"]) for a in pending] == [
        ("drafts.create", 1, "medium")
    ]
    assert api.get("/api/v1/drafts").json() == []

    # Approving creates the draft.
    approved = api.post(
        f"/api/v1/approvals/{pending[0]['id']}/approve",
        json={"payload_hash": pending[0]["payload_hash"]},
    ).json()
    assert approved["status"] == "executed"
    assert [d["title"] for d in api.get("/api/v1/drafts").json()] == ["Hello"]

    # Enable auto-run for Level 1: the next draft is created without approval.
    updated = api.patch(
        f"/api/v1/organizations/{org['org']['id']}/settings", json={"auto_execute_level_1": True}
    )
    assert updated.json()["settings"]["auto_execute_level_1"] is True
    draft_task()
    assert len(api.get("/api/v1/drafts").json()) == 2
    assert api.get("/api/v1/approvals").json() == []
    assert ("organization.policy_updated",) in db.execute(
        "SELECT action FROM audit_logs"
    ).fetchall()


def test_webhook_management(org: dict[str, Any], make_api: Any) -> None:
    api = org["api"]
    created = _webhook(api, "https://hooks.example.com/abc", name="ops")
    assert created["secret"].startswith("whsec_")
    listed = api.get("/api/v1/integrations/webhooks").json()
    assert "secret" not in listed[0]
    assert "secret_encrypted" not in listed[0]
    assert (
        api.post(
            "/api/v1/integrations/webhooks",
            json={"name": "ops", "url": "https://hooks.example.com/x"},
        ).status_code
        == 409
    )

    rotated = api.post(f"/api/v1/integrations/webhooks/{created['id']}/rotate-secret").json()
    assert rotated["secret"] != created["secret"]

    catalog = {i["key"]: i for i in api.get("/api/v1/integrations").json()}
    assert catalog["webhooks"]["status"] == "connected"
    assert catalog["slack"]["status"] == "not_configured"

    strict = make_api(model_provider=ScriptedProvider([]), allow_private_webhook_targets=False)
    register(strict, "strict@example.com")
    strict_org = create_org(strict, "Strict")
    strict.headers["X-Organization-ID"] = strict_org["id"]
    blocked = strict.post(
        "/api/v1/integrations/webhooks",
        json={"name": "internal", "url": "http://169.254.169.254/latest/meta-data"},
    )
    assert blocked.status_code == 422
    assert blocked.json()["error"]["code"] == "invalid_webhook_target"
