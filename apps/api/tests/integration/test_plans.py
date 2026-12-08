"""Plans: limits are enforced by the API from real counts, usage is reported from records,
and only an operator (the CLI) changes a plan."""

import asyncio
from datetime import UTC, datetime
from typing import Any

import pytest

from app.cli import set_plan
from app.core.config import Settings
from app.core.plans import PLAN_LIMITS, Plan, PlanLimits
from app.db.session import create_engine, create_session_factory
from app.services.plans import month_bounds
from tests.integration.helpers import create_org, register
from tests.integration.test_runtime import ScriptedProvider, run_worker_once

pytestmark = pytest.mark.integration

TINY = PlanLimits(members=2, agents=1, workflows=1, documents=1, monthly_tokens=1_000)
CONFIG = {
    "instructions": "Answer questions about our consulting services clearly.",
    "model_id": "claude-opus-5-5",
    "effort": "medium",
    "tools": [],
}


@pytest.fixture
def acme(make_api: Any) -> dict[str, Any]:
    api = make_api(model_provider=ScriptedProvider([]))
    register(api, "ada@example.com")
    org = create_org(api, "Acme")
    api.headers["X-Organization-ID"] = org["id"]
    return {"api": api, "org": org}


def _usage(acme: dict[str, Any]) -> dict[str, Any]:
    response = acme["api"].get(f"/api/v1/organizations/{acme['org']['id']}/usage")
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def test_usage_reports_plan_limits_and_real_counts(acme: dict[str, Any], db: Any) -> None:
    body = _usage(acme)
    assert body["plan"] == "free"
    assert body["billing_connected"] is False
    assert body["limits"] == PLAN_LIMITS[Plan.FREE].as_dict()
    assert body["used"] == {
        "members": 1,
        "agents": 0,
        "workflows": 0,
        "documents": 0,
        "monthly_tokens": 0,
    }
    api = acme["api"]
    assert api.post("/api/v1/agents", json={"name": "Helper", "config": CONFIG}).status_code == 201
    db.execute(
        "INSERT INTO usage_records (id, organization_id, source, provider, model_id, "
        "input_tokens, output_tokens, cache_read_input_tokens, cache_creation_input_tokens, "
        "created_at) VALUES (gen_random_uuid(), %s, 'agent_run', 'anthropic', 'm', 120, 30, 0, "
        "0, now()), (gen_random_uuid(), %s, 'agent_run', 'anthropic', 'm', 999, 1, 0, 0, "
        "date_trunc('month', now()) - interval '1 day')",
        (acme["org"]["id"], acme["org"]["id"]),
    )
    used = _usage(acme)["used"]
    assert used["agents"] == 1
    assert used["monthly_tokens"] == 150  # last month's usage doesn't count
    assert acme["api"].get(f"/api/v1/organizations/{acme['org']['id']}").json()["plan"] == "free"


def test_limits_are_enforced_on_create(
    acme: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(PLAN_LIMITS, Plan.FREE, TINY)
    api, org_id = acme["api"], acme["org"]["id"]

    assert api.post("/api/v1/agents", json={"name": "One", "config": CONFIG}).status_code == 201
    second = api.post("/api/v1/agents", json={"name": "Two", "config": CONFIG})
    assert second.status_code == 403
    assert second.json()["error"]["code"] == "plan_limit_reached"
    assert "Free plan allows 1 agents" in second.json()["error"]["message"]
    template = api.post("/api/v1/agents/from-template", json={"agent_type": "research"})
    assert template.status_code == 403

    invite = f"/api/v1/organizations/{org_id}/invitations"
    assert api.post(invite, json={"email": "bea@example.com", "role": "member"}).status_code == 201
    # Ada plus Bea's pending invitation fill the two seats.
    full = api.post(invite, json={"email": "cy@example.com", "role": "member"})
    assert full.status_code == 403

    docs = "/api/v1/knowledge/documents"
    assert api.post(docs, json={"title": "A", "text": "First document."}).status_code == 201
    assert api.post(docs, json={"title": "B", "text": "Second document."}).status_code == 403


def test_monthly_token_limit_stops_new_model_work(
    acme: dict[str, Any], db: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(PLAN_LIMITS, Plan.FREE, TINY)
    api = acme["api"]
    agent = api.post("/api/v1/agents", json={"name": "Helper", "config": CONFIG}).json()
    db.execute(
        "INSERT INTO usage_records (id, organization_id, source, provider, model_id, "
        "input_tokens, output_tokens, cache_read_input_tokens, cache_creation_input_tokens, "
        "created_at) VALUES (gen_random_uuid(), %s, 'agent_run', 'anthropic', 'm', 900, 100, 0, "
        "0, now())",
        (acme["org"]["id"],),
    )
    task = api.post(
        "/api/v1/tasks", json={"input": "Summarise our pipeline", "agent_id": agent["id"]}
    )
    assert task.status_code == 403
    assert task.json()["error"]["code"] == "plan_limit_reached"
    test_run = api.post(f"/api/v1/agents/{agent['id']}/test", json={"input": "hi"})
    assert test_run.status_code == 403


def test_queued_work_stops_at_the_token_limit(
    acme: dict[str, Any], db: Any, api_settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Work queued before the limit was reached (or by a schedule) fails without a model call."""
    monkeypatch.setitem(PLAN_LIMITS, Plan.FREE, TINY)
    api = acme["api"]
    agent = api.post("/api/v1/agents", json={"name": "Helper", "config": CONFIG}).json()
    task = api.post("/api/v1/tasks", json={"input": "Summarise", "agent_id": agent["id"]})
    assert task.status_code == 202, task.text
    db.execute(
        "INSERT INTO usage_records (id, organization_id, source, provider, model_id, "
        "input_tokens, output_tokens, cache_read_input_tokens, cache_creation_input_tokens, "
        "created_at) VALUES (gen_random_uuid(), %s, 'agent_run', 'anthropic', 'm', 1000, 0, 0, "
        "0, now())",
        (acme["org"]["id"],),
    )
    provider = ScriptedProvider([])  # any model call would fail the test: nothing is scripted
    assert run_worker_once(api_settings, provider) == "failed"
    detail = api.get(f"/api/v1/tasks/{task.json()['id']}").json()
    assert detail["error_code"] == "plan_limit_reached"


def test_only_an_operator_changes_the_plan(
    acme: dict[str, Any], api_settings: Settings, db: Any
) -> None:
    api, org_id = acme["api"], acme["org"]["id"]
    refused = api.patch(
        f"/api/v1/organizations/{org_id}", json={"name": "Acme", "plan": "business"}
    )
    assert refused.status_code == 422  # not a field tenants can set

    async def go(slug: str) -> str | None:
        engine = create_engine(api_settings.database_url)
        try:
            return await set_plan(create_session_factory(engine), slug, Plan.TEAM)
        finally:
            await engine.dispose()

    assert asyncio.run(go(acme["org"]["slug"]), loop_factory=asyncio.SelectorEventLoop) == "free"
    assert asyncio.run(go("no-such-org"), loop_factory=asyncio.SelectorEventLoop) is None
    body = _usage(acme)
    assert body["plan"] == "team"
    assert body["limits"]["members"] == PLAN_LIMITS[Plan.TEAM].members
    audit = db.execute(
        "SELECT actor_user_id, metadata FROM audit_logs WHERE action = 'organization.plan_changed'"
    ).fetchone()
    assert audit == (None, {"from": "free", "to": "team", "by": "operator"})


def test_month_bounds_roll_over_the_year() -> None:
    start, end = month_bounds(datetime(2026, 12, 31, 23, 59, tzinfo=UTC))
    assert (start, end) == (datetime(2026, 12, 1, tzinfo=UTC), datetime(2027, 1, 1, tzinfo=UTC))
