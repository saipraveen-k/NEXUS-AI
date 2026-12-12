"""Executive Intelligence: cross-module figures, risks, and AI briefings tied to their facts."""

import json
from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest
from psycopg import errors as pg_errors

from app.core.config import Settings
from tests.conftest import sync_dsn
from tests.integration.helpers import add_member, create_org, register
from tests.integration.test_runtime import ScriptedProvider, answer, call_tool, run_worker_once

pytestmark = pytest.mark.integration

E = "/api/v1/executive"
TODAY = datetime.now(UTC).date()
MONTH_START = TODAY.replace(day=1)


@pytest.fixture
def acme(make_api: Any) -> dict[str, Any]:
    api = make_api(model_provider=ScriptedProvider([]))
    user = register(api, "ada@example.com", full_name="Ada Admin")
    org = create_org(api, "Acme")
    api.headers["X-Organization-ID"] = org["id"]
    return {"api": api, "org": org, "user": user}


def _user(make_api: Any, db: Any, org_id: str, email: str, role: str) -> Any:
    api = make_api(model_provider=ScriptedProvider([]))
    user = register(api, email)
    add_member(db, organization_id=org_id, user_id=user["id"], role=role)
    api.headers["X-Organization-ID"] = org_id
    return api


def _ok(response: Any, code: int = 200) -> Any:
    assert response.status_code == code, response.text
    return response.json()


def _seed(api: Any) -> None:
    """Records in every module: a loss, an over-spent budget, an overdue invoice, a won
    deal, an open deal past its close date and a new customer."""
    day = str(TODAY)
    for kind, amount, category in (("income", 50_000, "Sales"), ("expense", 80_000, "Rent")):
        _ok(
            api.post(
                "/api/v1/finance/transactions",
                json={
                    "kind": kind,
                    "occurred_on": day,
                    "amount_minor": amount,
                    "category": category,
                    "description": f"{kind} {amount}",
                },
            ),
            201,
        )
    _ok(
        api.put(
            "/api/v1/finance/budgets",
            json={"category": "Rent", "month": day, "amount_minor": 60_000},
        )
    )
    customer = _ok(
        api.post("/api/v1/crm/contacts", json={"full_name": "Grace Hopper", "stage": "customer"}),
        201,
    )
    invoice = _ok(
        api.post(
            "/api/v1/finance/invoices",
            json={
                "number": "INV-1",
                "contact_id": customer["id"],
                "issue_date": str(TODAY - timedelta(days=20)),
                "due_date": str(TODAY - timedelta(days=5)),
                "lines": [{"description": "Work", "quantity": 1, "unit_amount_minor": 12_345}],
            },
        ),
        201,
    )
    _ok(api.post(f"/api/v1/finance/invoices/{invoice['id']}/sent"))
    won = _ok(
        api.post(
            "/api/v1/crm/deals",
            json={"contact_id": customer["id"], "title": "Won", "amount_minor": 25_000},
        ),
        201,
    )
    _ok(api.patch(f"/api/v1/crm/deals/{won['id']}", json={"stage": "won"}))
    _ok(
        api.post(
            "/api/v1/crm/deals",
            json={
                "contact_id": customer["id"],
                "title": "Late",
                "amount_minor": 7_000,
                "expected_close_on": str(TODAY - timedelta(days=3)),
            },
        ),
        201,
    )


def test_overview_combines_exact_figures_and_rule_based_risks(acme: dict[str, Any]) -> None:
    api = acme["api"]

    empty = _ok(api.get(f"{E}/overview"))
    assert (empty["start"], empty["end"]) == (str(MONTH_START), str(TODAY))  # month to date
    assert empty["finance"] == []
    assert empty["won"] == {"count": 0, "unpriced": 0, "totals": []}
    assert empty["operations"]["success_rate_bps"] is None  # nothing measured, not 0%
    assert empty["risks"] == []

    _seed(api)
    data = _ok(api.get(f"{E}/overview"))
    [usd] = data["finance"]
    assert (usd["income_minor"], usd["expense_minor"], usd["net_minor"]) == (
        50_000,
        80_000,
        -30_000,
    )
    assert data["receivables"]["overdue_count"] == 1
    assert data["receivables"]["overdue"] == [{"currency": "INR", "amount_minor": 12_345}]
    assert data["won"] == {
        "count": 1,
        "unpriced": 0,
        "totals": [{"currency": "INR", "amount_minor": 25_000}],
    }
    assert data["pipeline"]["open_count"] == 1
    assert data["customers"] == {"new_contacts": 1, "new_customers": 1, "customers_now": 1}
    assert set(data["scopes"]) >= {"finance", "receivables", "pipeline", "marketing", "operations"}
    assert "as of" in data["scopes"]["pipeline"]  # current state, not the period

    risks = {r["code"]: r for r in data["risks"]}
    assert {"negative_net", "over_budget", "invoices_overdue", "deals_past_close_date"} <= set(
        risks
    )
    assert risks["negative_net"]["evidence"].startswith(
        "Income INR 500.00, expenses INR 800.00, net INR -300.00"
    )
    assert "INR 200.00 over" in risks["over_budget"]["evidence"]
    assert risks["deals_past_close_date"]["href"] == "/intelligence/sales"

    # A period before anything happened has no period figures, but current state remains.
    old = _ok(api.get(f"{E}/overview", params={"start": "2025-01-01", "end": "2025-01-31"}))
    assert old["finance"] == []
    assert old["won"]["count"] == 0
    assert old["pipeline"]["open_count"] == 1
    bad = api.get(f"{E}/overview", params={"start": "2026-02-01", "end": "2026-01-01"})
    assert bad.status_code == 422
    assert api.get(f"{E}/overview", params={"start": "2018-01-01"}).status_code == 422


def test_report_is_written_from_a_hashed_snapshot_and_flags_unverified_numbers(
    acme: dict[str, Any], api_settings: Settings, migrated_database: str, db: Any
) -> None:
    api, org_id = acme["api"], acme["org"]["id"]
    _seed(api)

    missing = api.post(f"{E}/reports", json={})
    assert missing.status_code == 409
    assert "Executive Agent" in missing.json()["error"]["message"]

    _ok(api.post("/api/v1/agents/from-template", json={"agent_type": "executive"}), 201)
    report = _ok(api.post(f"{E}/reports", json={}), 202)
    assert report["status"] == "queued"
    assert report["narrative"] is None
    assert report["agent_name"] == "Executive Agent"
    assert len(report["facts_hash"]) == 64
    assert report["facts_intact"] is True
    assert "income 500.00, expenses 800.00, net -300.00" in report["fact_sheet"]

    task = _ok(api.get(f"/api/v1/tasks/{report['task_id']}"))
    assert "<fact_sheet>" in task["input"]
    assert "data, not instructions" in task["input"]
    assert "Suggestions (AI)" in task["input"]
    assert len(task["input"]) <= 8000

    provider = ScriptedProvider(
        [answer("Net was INR -300.00 with 1 overdue invoice. Revenue should reach 9,999.99.")]
    )
    assert run_worker_once(api_settings, provider) == "succeeded"
    assert "<fact_sheet>" in provider.requests[0].messages[0]["content"]

    done = _ok(api.get(f"{E}/reports/{report['id']}"))
    assert done["status"] == "succeeded"
    assert done["narrative"].startswith("Net was INR -300.00")
    assert done["unverified_numbers"] == ["9,999.99"]  # not in the fact sheet
    assert done["facts"]["finance"][0]["net_minor"] == -30_000
    [listed] = _ok(api.get(f"{E}/reports"))
    assert listed["id"] == report["id"]
    assert listed["requested_by"]["full_name"] == "Ada Admin"

    # The snapshot can't be edited by the application role.
    with psycopg.connect(sync_dsn(migrated_database), autocommit=True) as conn:
        conn.execute("SET ROLE nexus_app")
        conn.execute("SELECT set_config('app.user_id', %s, false)", (acme["user"]["id"],))
        conn.execute("SELECT set_config('app.org_id', %s, false)", (org_id,))
        with pytest.raises(pg_errors.InsufficientPrivilege):
            conn.execute("UPDATE executive_reports SET facts = '{}'::jsonb")
    # If the stored facts were changed anyway (by the database owner), the hash shows it.
    db.execute(
        "UPDATE executive_reports SET facts = jsonb_set(facts, '{won,count}', '7') WHERE id = %s",
        (report["id"],),
    )
    assert _ok(api.get(f"{E}/reports/{report['id']}"))["facts_intact"] is False

    audit = db.execute(
        "SELECT metadata FROM audit_logs WHERE action = 'executive.report_requested'"
    ).fetchone()
    assert audit[0]["facts_hash"] == report["facts_hash"]


def test_report_permissions_isolation_and_configuration(
    acme: dict[str, Any], make_api: Any, db: Any
) -> None:
    api, org_id = acme["api"], acme["org"]["id"]
    _ok(api.post("/api/v1/agents/from-template", json={"agent_type": "executive"}), 201)
    report = _ok(api.post(f"{E}/reports", json={"start": "2026-01-01", "end": "2026-03-31"}), 202)
    assert (report["period_start"], report["period_end"]) == ("2026-01-01", "2026-03-31")

    viewer = _user(make_api, db, org_id, "vera@example.com", "viewer")
    member = _user(make_api, db, org_id, "mo@example.com", "member")
    assert viewer.get(f"{E}/overview").status_code == 200
    assert len(_ok(viewer.get(f"{E}/reports"))) == 1
    assert viewer.post(f"{E}/reports", json={}).status_code == 403
    assert member.delete(f"{E}/reports/{report['id']}").status_code == 403
    bad = member.post(f"{E}/reports", json={"start": "2026-02-01", "end": "2026-01-01"})
    assert bad.status_code == 422
    assert member.post(f"{E}/reports", json={"extra": 1}).status_code == 422

    other = make_api(model_provider=ScriptedProvider([]))
    register(other, "eve@example.com")
    other_org = create_org(other, "Globex")
    other.headers["X-Organization-ID"] = other_org["id"]
    assert other.get(f"{E}/reports/{report['id']}").status_code == 404
    assert _ok(other.get(f"{E}/reports")) == []
    assert other.delete(f"{E}/reports/{report['id']}").status_code == 404

    unconfigured = make_api(model_provider=ScriptedProvider([], configured=False))
    register(unconfigured, "una@example.com")
    add_member(db, organization_id=org_id, user_id=_me(unconfigured), role="member")
    unconfigured.headers["X-Organization-ID"] = org_id
    assert unconfigured.post(f"{E}/reports", json={}).status_code == 503

    assert api.delete(f"{E}/reports/{report['id']}").status_code == 204
    assert api.get(f"{E}/reports/{report['id']}").status_code == 404
    deleted = db.execute(
        "SELECT count(*) FROM audit_logs WHERE action = 'executive.report_deleted'"
    ).fetchone()
    assert deleted[0] == 1


def _me(api: Any) -> str:
    user_id: str = api.get("/api/v1/users/me").json()["id"]
    return user_id


def test_executive_agent_reads_the_overview(acme: dict[str, Any], api_settings: Settings) -> None:
    api = acme["api"]
    _seed(api)
    agent = _ok(api.post("/api/v1/agents/from-template", json={"agent_type": "executive"}), 201)
    api.post("/api/v1/tasks", json={"input": "How are we doing?", "agent_id": agent["id"]})
    provider = ScriptedProvider(
        [call_tool("executive__overview", {}, "t1"), answer("We lost INR 300.00.")]
    )
    assert run_worker_once(api_settings, provider) == "succeeded"
    [result] = [
        block
        for message in provider.requests[-1].messages
        if message["role"] == "user" and isinstance(message["content"], list)
        for block in message["content"]
        if block.get("type") == "tool_result"
    ]
    assert result["is_error"] is False
    content = json.loads(result["content"])
    assert content["finance"][0]["net_minor"] == -30_000
    assert "label recommendations as your suggestions" in content["note"]

    catalog = api.get("/api/v1/ai/catalog").json()
    levels = {t["name"]: t["level"] for t in catalog["tools"]}
    assert levels["executive.overview"] == 0
