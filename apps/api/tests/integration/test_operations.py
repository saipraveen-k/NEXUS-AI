"""Operations Intelligence: measured task, approval and workflow health, backlog and findings."""

import json
from typing import Any

import pytest

from app.core.config import Settings
from tests.integration.helpers import add_member, create_org, register
from tests.integration.test_runtime import ScriptedProvider, answer, call_tool, run_worker_once
from tests.integration.test_workflows import tick

pytestmark = pytest.mark.integration

OVERVIEW = "/api/v1/operations/overview"


@pytest.fixture
def acme(make_api: Any) -> dict[str, Any]:
    api = make_api(model_provider=ScriptedProvider([]))
    user = register(api, "ada@example.com", full_name="Ada Admin")
    org = create_org(api, "Acme")
    api.headers["X-Organization-ID"] = org["id"]
    agent = api.post(
        "/api/v1/agents",
        json={
            "name": "Analyst",
            "config": {
                "instructions": "Answer questions about operations.",
                "model_id": "claude-opus-5-5",
                "effort": "low",
                "tools": ["operations.overview", "operations.recent_failures"],
            },
        },
    )
    assert agent.status_code == 201, agent.text
    return {"api": api, "org": org, "user": user, "agent": agent.json()}


def _ok(response: Any) -> dict[str, Any]:
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def _workflow(api: Any, agent_id: str, **extra: Any) -> dict[str, Any]:
    steps = [
        {"name": "Collect", "agent_id": agent_id, "instruction": "Collect the numbers."},
        {"name": "Report", "agent_id": agent_id, "instruction": "Write the report."},
    ]
    response = api.post("/api/v1/workflows", json={"name": "Daily report", "steps": steps, **extra})
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def _run(api: Any, settings: Settings, workflow_id: str, outcomes: list[Any]) -> str:
    """Start a run and drive it with the worker; each outcome is one step's model result."""
    run = api.post(f"/api/v1/workflows/{workflow_id}/runs").json()
    for outcome in outcomes:
        tick(settings)
        run_worker_once(settings, ScriptedProvider([outcome]))
    tick(settings)
    run_id: str = run["id"]
    return run_id


def _pin_step_times(db: Any, run_id: str, step: int, wait: int, run: int) -> None:
    db.execute(
        "UPDATE tasks SET created_at = now() - interval '1 hour', "
        "started_at = now() - interval '1 hour' + make_interval(secs => %s), "
        "finished_at = now() - interval '1 hour' + make_interval(secs => %s) "
        "WHERE workflow_run_id = %s AND workflow_step = %s",
        (wait, wait + run, run_id, step),
    )


def test_measures_workflows_tasks_and_steps(
    acme: dict[str, Any], api_settings: Settings, db: Any
) -> None:
    api, agent_id = acme["api"], acme["agent"]["id"]

    empty = _ok(api.get(OVERVIEW))
    assert empty["tasks"]["created"] == 0
    assert empty["tasks"]["success_rate_bps"] is None  # nothing to measure, not 0%
    assert empty["tasks"]["median_run_seconds"] is None
    assert empty["workflows"] == []
    assert empty["findings"] == []

    workflow = _workflow(api, agent_id)
    ok_run = _run(api, api_settings, workflow["id"], [answer("12 orders"), answer("Report.")])
    failed_run = _run(api, api_settings, workflow["id"], [RuntimeError("boom")])
    _pin_step_times(db, ok_run, 0, wait=10, run=20)
    _pin_step_times(db, ok_run, 1, wait=4, run=600)
    _pin_step_times(db, failed_run, 0, wait=30, run=40)

    data = _ok(api.get(OVERVIEW, params={"days": 7}))
    assert data["days"] == 7
    tasks = data["tasks"]
    assert (tasks["created"], tasks["succeeded"], tasks["failed"]) == (3, 2, 1)
    assert tasks["success_rate_bps"] == 6_666  # 2 of 3, truncated, never rounded up
    assert tasks["median_wait_seconds"] == 10  # median of 10, 4, 30
    assert tasks["median_run_seconds"] == 40  # median of 20, 600, 40
    [failure] = tasks["failures_by_error"]
    assert failure["count"] == 1

    [health] = data["workflows"]
    assert health["name"] == "Daily report"
    assert (health["runs"], health["succeeded"], health["failed"]) == (2, 1, 1)
    assert health["success_rate_bps"] == 5_000
    assert health["last_run_status"] == "failed"
    assert health["top_error"] == {"error_code": "step_failed", "count": 1}
    assert health["schedule_late"] is False

    steps = {(s["step_index"], s["step_name"]): s for s in data["steps"]}
    assert set(steps) == {(0, "Collect"), (1, "Report")}
    collect = steps[(0, "Collect")]
    assert (collect["tasks"], collect["failed"]) == (2, 1)
    assert collect["median_wait_seconds"] == 20  # median of 10 and 30
    assert collect["median_run_seconds"] == 30  # median of 20 and 40
    assert steps[(1, "Report")]["median_run_seconds"] == 600


def test_backlog_and_findings_state_their_evidence(
    acme: dict[str, Any], api_settings: Settings, db: Any
) -> None:
    api, agent_id, org_id = acme["api"], acme["agent"]["id"], acme["org"]["id"]

    # A scheduled workflow whose run is an hour overdue: the worker isn't running.
    scheduled = _workflow(
        api, agent_id, name="Hourly sync", trigger_type="schedule", schedule_interval_minutes=60
    )
    db.execute(
        "UPDATE workflows SET next_run_at = now() - interval '1 hour' WHERE id = %s",
        (scheduled["id"],),
    )
    # A task waiting 20 minutes for a worker, and one whose worker stopped renewing its lease.
    waiting = api.post("/api/v1/tasks", json={"input": "Waiting", "agent_id": agent_id}).json()
    db.execute(
        "UPDATE tasks SET created_at = now() - interval '20 minutes' WHERE id = %s",
        (waiting["id"],),
    )
    stuck = api.post("/api/v1/tasks", json={"input": "Stuck", "agent_id": agent_id}).json()
    db.execute(
        "UPDATE tasks SET status = 'running', started_at = now() - interval '10 minutes', "
        "worker_id = 'gone', lease_expires_at = now() - interval '5 minutes' WHERE id = %s",
        (stuck["id"],),
    )
    # Approvals: one pending for two days, one expired unanswered, one decided in 30 minutes.
    # (status, created hours ago, expires in hours, decided hours after creation)
    for status, created, expires, decided in (
        ("pending", 48, 12, None),
        ("expired", 72, -24, None),
        ("rejected", 24, 12, 0.5),
    ):
        db.execute(
            "INSERT INTO approvals (organization_id, agent_name, tool_name, level, risk, title, "
            "payload, payload_hash, status, expires_at, created_at, decided_at) VALUES "
            "(%(org)s, 'Analyst', 'integrations.send_webhook', 1, 'medium', 'Send', "
            "%(payload)s, %(hash)s, %(status)s, now() + make_interval(hours => %(exp)s), "
            "now() - make_interval(hours => %(created)s), "
            "now() - make_interval(hours => %(created)s) "
            "+ make_interval(secs => %(decided)s * 3600))",
            {
                "org": org_id,
                "payload": json.dumps({"a": 1}),
                "hash": "0" * 64,
                "status": status,
                "exp": expires,
                "created": created,
                "decided": decided,
            },
        )
    # Cross-module backlog: an overdue follow-up and an overdue invoice.
    contact = api.post(
        "/api/v1/crm/contacts", json={"full_name": "Grace Hopper", "stage": "customer"}
    ).json()
    db.execute(
        "UPDATE contacts SET next_follow_up_on = current_date - 3 WHERE id = %s",
        (contact["id"],),
    )

    data = _ok(api.get(OVERVIEW))
    assert data["tasks"]["queued"] == 1
    assert data["tasks"]["oldest_queued_seconds"] >= 20 * 60
    assert data["tasks"]["stalled"] == 1
    approvals = data["approvals"]
    assert (approvals["pending"], approvals["decided"], approvals["expired"]) == (1, 1, 1)
    assert approvals["median_decision_seconds"] == 1_800
    assert approvals["oldest_pending_seconds"] >= 2 * 86_400 - 60
    assert approvals["expiring_within_24h"] == 1
    assert approvals["by_tool"][0]["tool_name"] == "integrations.send_webhook"

    backlog = {b["key"]: b for b in data["backlog"]}
    assert backlog["follow_ups_overdue"]["count"] == 1
    assert backlog["approvals_pending"]["count"] == 1
    assert backlog["invoices_overdue"]["count"] == 0
    assert backlog["tasks_queued"]["href"] == "/tasks"

    codes = [f["code"] for f in data["findings"]]
    assert codes[:2] == ["tasks_stalled", "schedule_late"]  # critical first
    assert {"queue_waiting", "approvals_waiting", "approvals_expired", "follow_ups_overdue"} <= set(
        codes
    )
    late = next(f for f in data["findings"] if f["code"] == "schedule_late")
    assert "Hourly sync" in late["title"]
    assert "worker" in late["evidence"]
    waiting_finding = next(f for f in data["findings"] if f["code"] == "queue_waiting")
    assert "1 queued" in waiting_finding["evidence"]


def test_operations_is_isolated_and_readable_by_viewers(
    acme: dict[str, Any], api_settings: Settings, make_api: Any, db: Any
) -> None:
    api, agent_id = acme["api"], acme["agent"]["id"]
    workflow = _workflow(api, agent_id)
    _run(api, api_settings, workflow["id"], [answer("a"), answer("b")])

    viewer = make_api(model_provider=ScriptedProvider([]))
    viewer_user = register(viewer, "vera@example.com")
    add_member(db, organization_id=acme["org"]["id"], user_id=viewer_user["id"], role="viewer")
    viewer.headers["X-Organization-ID"] = acme["org"]["id"]
    assert _ok(viewer.get(OVERVIEW))["tasks"]["succeeded"] == 2

    other = make_api(model_provider=ScriptedProvider([]))
    register(other, "eve@example.com")
    other_org = create_org(other, "Globex")
    other.headers["X-Organization-ID"] = other_org["id"]
    theirs = _ok(other.get(OVERVIEW))
    assert theirs["tasks"]["created"] == 0
    assert theirs["workflows"] == []
    assert theirs["steps"] == []

    # Not a member: the organization isn't visible at all.
    other.headers["X-Organization-ID"] = acme["org"]["id"]
    assert other.get(OVERVIEW).status_code == 404
    assert api.get(OVERVIEW, params={"days": 0}).status_code == 422


def test_operations_agent_reads_measurements(acme: dict[str, Any], api_settings: Settings) -> None:
    api, agent_id = acme["api"], acme["agent"]["id"]
    workflow = _workflow(api, agent_id)
    _run(api, api_settings, workflow["id"], [RuntimeError("model unavailable")])

    api.post("/api/v1/tasks", json={"input": "What is failing?", "agent_id": agent_id})
    provider = ScriptedProvider(
        [
            call_tool("operations__overview", {"days": 7}, "t1"),
            call_tool("operations__recent_failures", {"limit": 5}, "t2"),
            answer("One workflow step failed."),
        ]
    )
    assert run_worker_once(api_settings, provider) == "succeeded"
    results = [
        block
        for message in provider.requests[-1].messages
        if message["role"] == "user" and isinstance(message["content"], list)
        for block in message["content"]
        if block.get("type") == "tool_result"
    ]
    contents = {r["tool_use_id"]: r for r in results}
    assert contents["t1"]["is_error"] is False
    assert "Daily report" in contents["t1"]["content"]
    assert "label any improvement you propose as your suggestion" in contents["t1"]["content"]
    assert contents["t2"]["is_error"] is False
    failures = json.loads(contents["t2"]["content"])["failed_tasks"]
    assert [(f["workflow"], f["workflow_step"]) for f in failures] == [("Daily report", 0)]
    assert failures[0]["title"].endswith("Collect")

    catalog = api.get("/api/v1/ai/catalog").json()
    levels = {
        t["name"]: t["level"] for t in catalog["tools"] if t["name"].startswith("operations.")
    }
    assert levels == {"operations.overview": 0, "operations.recent_failures": 0}
