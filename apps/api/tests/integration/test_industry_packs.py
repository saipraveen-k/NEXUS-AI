"""Industry packs add real, editable agents and manual workflows; re-applying is safe."""

from typing import Any

import pytest

from app.core.plans import PLAN_LIMITS, Plan, PlanLimits
from tests.integration.helpers import add_member, create_org, register

pytestmark = pytest.mark.integration


@pytest.fixture
def acme(make_api: Any) -> dict[str, Any]:
    api = make_api()
    register(api, "ada@example.com")
    org = create_org(api, "Acme")
    api.headers["X-Organization-ID"] = org["id"]
    return {"api": api, "org": org}


def test_apply_a_pack_then_apply_it_again(acme: dict[str, Any], db: Any) -> None:
    api = acme["api"]
    packs = api.get("/api/v1/agents/industry-packs").json()
    assert {p["key"] for p in packs} >= {"professional_services", "ecommerce", "saas"}

    first = api.post("/api/v1/agents/industry-packs/professional_services/apply")
    assert first.status_code == 200, first.text
    body = first.json()
    assert body["agents_created"] == ["Sales Agent", "Customer Success Agent", "Finance Agent"]
    assert body["workflows_created"] == ["Qualify a new enquiry", "Receivables review"]

    workflows = api.get("/api/v1/workflows").json()
    assert {w["trigger_type"] for w in workflows} == {"manual"}  # nothing runs on its own
    agents = {a["name"]: a for a in api.get("/api/v1/agents").json()}
    detail = api.get(f"/api/v1/agents/{agents['Finance Agent']['id']}").json()
    assert "Industry focus:" in detail["config"]["instructions"]

    again = api.post("/api/v1/agents/industry-packs/professional_services/apply").json()
    assert again["agents_created"] == []
    assert len(again["agents_reused"]) == 3
    assert again["workflows_skipped"] == ["Qualify a new enquiry", "Receivables review"]
    assert len(api.get("/api/v1/agents").json()) == 3

    # A second pack reuses the shared Customer Success agent.
    shop = api.post("/api/v1/agents/industry-packs/ecommerce/apply").json()
    assert shop["agents_reused"] == ["Customer Success Agent"]
    audit = db.execute(
        "SELECT count(*) FROM audit_logs WHERE action = 'industry_pack.applied'"
    ).fetchone()
    assert audit == (3,)


def test_pack_checks_the_plan_first_and_needs_an_admin(
    acme: dict[str, Any], db: Any, make_api: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(
        PLAN_LIMITS,
        Plan.FREE,
        PlanLimits(members=5, agents=2, workflows=10, documents=10, monthly_tokens=10),
    )
    api = acme["api"]
    refused = api.post("/api/v1/agents/industry-packs/saas/apply")
    assert refused.status_code == 403
    assert refused.json()["error"]["code"] == "plan_limit_reached"
    assert api.get("/api/v1/agents").json() == []  # nothing half-created
    assert api.post("/api/v1/agents/industry-packs/nope/apply").status_code == 404

    member = make_api()
    bea = register(member, "bea@example.com")
    add_member(db, organization_id=acme["org"]["id"], user_id=bea["id"], role="member")
    member.headers["X-Organization-ID"] = acme["org"]["id"]
    assert member.get("/api/v1/agents/industry-packs").status_code == 200
    assert member.post("/api/v1/agents/industry-packs/saas/apply").status_code == 403
