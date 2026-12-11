"""Model routing API: permissions, validation, history, metrics and preview."""

import uuid
from typing import Any

import pytest

from app.core.config import Settings
from tests.integration.helpers import add_member, create_org, register
from tests.integration.test_naie import (
    OVERLOADED,
    Script,
    answer,
    make_agent,
    run_worker,
    submit,
)

pytestmark = pytest.mark.integration

BASE = "/api/v1/ai/intelligence"


@pytest.fixture
def org(make_api: Any) -> dict[str, Any]:
    script = Script()
    api = make_api(model_provider=script.router())
    user = register(api, "admin@example.com")
    acme = create_org(api, "Acme")
    api.headers["X-Organization-ID"] = acme["id"]
    return {"api": api, "id": acme["id"], "user_id": user["id"], "script": script}


@pytest.fixture
def member(org: dict[str, Any], make_api: Any, db: Any) -> Any:
    api = make_api(model_provider=Script().router())
    user = register(api, "member@example.com")
    add_member(db, organization_id=org["id"], user_id=user["id"], role="member")
    api.headers["X-Organization-ID"] = org["id"]
    return api


def create(api: Any, **body: Any) -> dict[str, Any]:
    response = api.post(f"{BASE}/policies", json=body)
    assert response.status_code == 201, response.text
    created: dict[str, Any] = response.json()
    return created


def test_a_new_organization_uses_the_built_in_defaults(org: dict[str, Any]) -> None:
    status = org["api"].get(f"{BASE}/status").json()
    assert status["enabled"] is True
    assert status["policy"] is None
    assert {p["id"]: p["connected"] for p in status["providers"]} == {
        "anthropic": True,
        "gemini": True,
    }
    assert status["budget"]["spent_usd"] == "0"
    assert status["budget"]["limit_usd"] is None
    metrics = org["api"].get(f"{BASE}/metrics").json()
    assert (metrics["decisions"], metrics["attempts"], metrics["models"]) == (0, 0, [])


def test_registry_states_prices_and_availability(org: dict[str, Any]) -> None:
    models = {m["id"]: m for m in org["api"].get(f"{BASE}/models").json()}
    assert len(models) == 7
    sonnet = models["claude-sonnet-5-5"]
    assert sonnet["available"] is True
    assert sonnet["price"]["input_usd_per_mtok"] == "2"
    assert sonnet["price"]["source"].startswith("https://")
    create(org["api"], excluded_models=["claude-sonnet-5-5"], enabled_providers=["anthropic"])
    models = {m["id"]: m for m in org["api"].get(f"{BASE}/models").json()}
    assert "excluded" in models["claude-sonnet-5-5"]["unavailable_reason"]
    assert models["gemini-3.6-flash"]["available"] is False


def test_policy_lifecycle(org: dict[str, Any], db: Any) -> None:
    api = org["api"]
    first = create(api, name="Main", monthly_budget_usd="12.50", optimization="cost")
    assert (first["version"], first["monthly_budget_usd"]) == (1, "12.500000")
    assert first["privacy_policy"] == "protect_sensitive"

    changed = api.patch(
        f"{BASE}/policies/{first['id']}",
        json={
            "expected_version": 1,
            "changes": {"monthly_budget_usd": None, "provider_budgets_usd": {"anthropic": "5"}},
        },
    )
    assert changed.status_code == 200, changed.text
    body = changed.json()
    assert body["version"] == 2
    assert body["monthly_budget_usd"] is None
    assert body["provider_budgets_usd"] == {"anthropic": "5"}
    assert body["optimization"] == "cost"  # left alone

    stale = api.patch(
        f"{BASE}/policies/{first['id']}",
        json={"expected_version": 1, "changes": {"optimization": "quality"}},
    )
    assert stale.status_code == 409
    assert stale.json()["error"]["code"] == "policy_changed"

    second = create(api, name="Second")
    policies = api.get(f"{BASE}/policies").json()
    assert [(p["id"], p["is_active"]) for p in policies] == [
        (second["id"], True),
        (first["id"], False),
    ]
    assert api.get(f"{BASE}/status").json()["policy"]["id"] == second["id"]
    actions = db.execute(
        "SELECT action, actor_user_id::text FROM audit_logs WHERE action LIKE 'ai_policy.%' "
        "ORDER BY created_at"
    ).fetchall()
    assert actions == [
        ("ai_policy.created", org["user_id"]),
        ("ai_policy.updated", org["user_id"]),
        ("ai_policy.created", org["user_id"]),
    ]


@pytest.mark.parametrize(
    "body",
    [
        {"max_escalations": 4},
        {"max_escalations": -1},
        {"monthly_budget_usd": "0"},
        {"monthly_budget_usd": "-5"},
        {"monthly_budget_usd": "0.0000001"},
        {"allowed_models": ["gpt-9"]},
        {"allowed_models": []},
        {"enabled_providers": []},
        {"enabled_providers": ["openai"]},
        {"enabled_providers": ["gemini"], "allowed_models": ["claude-haiku-5-5"]},
        {"min_quality_score": 100},
        {"privacy_policy": "anything_goes"},
        {"provider_budgets_usd": {"openai": "1"}},
        {"scoring": {"weights": {"quality": 1.0}}},
        {"scoring": {"thresholds": {"simple_max": 70, "complex_min": 60}}},
        {"organization_id": str(uuid.uuid4())},
        {"version": 99},
    ],
)
def test_invalid_policies_are_refused(org: dict[str, Any], body: dict[str, Any]) -> None:
    api = org["api"]
    assert api.post(f"{BASE}/policies", json=body).status_code == 422
    policy = create(api)
    changed = api.patch(
        f"{BASE}/policies/{policy['id']}", json={"expected_version": 1, "changes": body}
    )
    assert changed.status_code == 422, changed.text
    assert api.get(f"{BASE}/policies").json() == [policy]


def test_members_can_read_but_not_change(org: dict[str, Any], member: Any) -> None:
    policy = create(org["api"])
    for path in ("status", "models", "policies", "decisions", "metrics"):
        assert member.get(f"{BASE}/{path}").status_code == 200, path
    assert member.post(f"{BASE}/policies", json={"name": "Mine"}).status_code == 403
    assert member.post(f"{BASE}/preview", json={"input": "Hi"}).status_code == 403
    assert (
        member.patch(
            f"{BASE}/policies/{policy['id']}",
            json={"expected_version": 1, "changes": {"optimization": "quality"}},
        ).status_code
        == 403
    )


def test_signed_out_people_see_nothing(make_api: Any) -> None:
    api = make_api()
    for path in ("status", "models", "policies", "decisions", "metrics"):
        assert api.get(f"{BASE}/{path}").status_code == 401, path


def test_other_organizations_are_not_found(
    org: dict[str, Any], make_api: Any, api_settings: Settings
) -> None:
    policy = create(org["api"])
    submit(org, "Hi")
    run_worker(api_settings, Script(answer("Hello.")))
    decision = org["api"].get(f"{BASE}/decisions").json()["items"][0]

    rival = make_api(model_provider=Script().router())
    register(rival, "rival@example.com")
    rival_org = create_org(rival, "Rival")
    rival.headers["X-Organization-ID"] = rival_org["id"]
    assert rival.get(f"{BASE}/decisions").json()["items"] == []
    assert rival.get(f"{BASE}/decisions/{decision['id']}").status_code == 404
    assert (
        rival.patch(
            f"{BASE}/policies/{policy['id']}",
            json={"expected_version": 1, "changes": {"optimization": "cost"}},
        ).status_code
        == 404
    )
    agent_id = make_agent(org)
    assert (
        rival.post(f"{BASE}/preview", json={"input": "Hi", "agent_id": agent_id}).status_code == 404
    )
    rival.headers["X-Organization-ID"] = org["id"]
    for path in ("status", "models", "policies", "decisions", "metrics"):
        assert rival.get(f"{BASE}/{path}").status_code == 404, path


def test_history_details_and_metrics_come_from_real_runs(
    org: dict[str, Any], api_settings: Settings
) -> None:
    api = org["api"]
    secret = "Unrepeatable phrase zebra-47"
    task_id = submit(org, secret)
    script = Script(OVERLOADED, answer("Done."))
    assert run_worker(api_settings, script) == "succeeded"

    page = api.get(f"{BASE}/decisions").json()
    assert [d["trigger"] for d in page["items"]] == ["failover", "initial"]
    assert [d["outcome"] for d in page["items"]] == ["succeeded", "failed"]
    assert page["next_before"] is None
    assert len(api.get(f"{BASE}/decisions", params={"trigger": "failover"}).json()["items"]) == 1
    assert len(api.get(f"{BASE}/decisions", params={"task_id": task_id}).json()["items"]) == 2

    one = api.get(f"{BASE}/decisions", params={"limit": 1}).json()
    rest = api.get(f"{BASE}/decisions", params={"before": one["next_before"]}).json()
    assert [d["id"] for d in rest["items"]] == [page["items"][1]["id"]]

    detail = api.get(f"{BASE}/decisions/{page['items'][0]['id']}")
    assert secret not in detail.text
    body = detail.json()
    assert [r["trigger"] for r in body["related"]] == ["initial", "failover"]
    assert body["execution"][0]["escalation_reason"] == "failover:provider_overloaded"
    tried = next(c for c in body["candidates"] if c["model_id"] == script.models[0])
    assert (tried["eligible"], "it was already tried" in tried["reasons"]) == (False, True)
    chosen = next(c for c in body["candidates"] if c["model_id"] == body["selected_model_id"])
    assert set(chosen["scores"]) == {"quality", "reliability", "tools", "cost", "latency"}

    metrics = api.get(f"{BASE}/metrics").json()
    assert (metrics["decisions"], metrics["failovers"], metrics["attempts"]) == (2, 1, 2)
    assert metrics["succeeded"] == 1
    assert metrics["unknown_cost_calls"] == 1  # the failed call's cost isn't known, and says so
    failed = next(m for m in metrics["models"] if m["model_id"] == script.models[0])
    assert (failed["failed"], failed["average_latency_ms"]) == (1, None)
    assert metrics["by_complexity"] == {"simple": {script.models[0]: 1}}


def test_budget_shows_spent_and_held(org: dict[str, Any], api_settings: Settings, db: Any) -> None:
    api = org["api"]
    create(api, monthly_budget_usd="5", enabled_providers=["anthropic"])
    submit(org, "Hi")
    run_worker(api_settings, Script(answer("Hello.", tokens=10_000)))
    submit(org, "Hi")
    run_worker(api_settings, Script(answer("Hello.", tokens=0)))  # usage not reported
    budget = api.get(f"{BASE}/status").json()["budget"]
    assert budget["spent_usd"] == "0.001500"
    assert float(budget["held_usd"]) > 0
    assert budget["unknown_cost_calls"] == 1
    assert budget["limit_usd"] == "5.000000"


def test_preview_explains_without_calling_or_saving(org: dict[str, Any], db: Any) -> None:
    api = org["api"]
    response = api.post(f"{BASE}/preview", json={"input": "What is a deposit?"})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["selected_model_id"] == "gemini-3.5-flash-lite"
    assert body["analysis"]["complexity_class"] == "simple"
    assert len(body["candidates"]) == 7

    agent_id = make_agent(org, routing_mode="fixed")
    fixed = api.post(f"{BASE}/preview", json={"input": "Hi", "agent_id": agent_id}).json()
    assert fixed["selected_model_id"] == "claude-opus-5-5"

    assert org["script"].requests == []
    assert db.execute("SELECT count(*) FROM model_routing_decisions").fetchone() == (0,)
    assert api.post(f"{BASE}/preview", json={"input": "  "}).status_code == 422
