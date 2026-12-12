"""Finance: ledger, voids, CSV import, summaries, budgets, invoices, isolation and agent tools."""

from datetime import date, timedelta
from typing import Any

import psycopg
import pytest
from psycopg import errors as pg_errors

from app.core.config import Settings
from tests.conftest import sync_dsn
from tests.integration.helpers import add_member, create_org, register
from tests.integration.test_runtime import ScriptedProvider, answer, call_tool, run_worker_once

pytestmark = pytest.mark.integration

F = "/api/v1/finance"


@pytest.fixture
def acme(make_api: Any) -> dict[str, Any]:
    api = make_api(model_provider=ScriptedProvider([]))
    user = register(api, "owner@example.com", full_name="Olive Owner")
    org = create_org(api, "Acme")
    api.headers["X-Organization-ID"] = org["id"]
    return {"api": api, "org": org, "user": user}


def _user(make_api: Any, db: Any, org_id: str, email: str, role: str) -> Any:
    api = make_api(model_provider=ScriptedProvider([]))
    user = register(api, email)
    add_member(db, organization_id=org_id, user_id=user["id"], role=role)
    api.headers["X-Organization-ID"] = org_id
    return api


def _tx(api: Any, kind: str, day: str, amount: int, **extra: Any) -> dict[str, Any]:
    body = {"kind": kind, "occurred_on": day, "description": f"{kind} {amount}"}
    response = api.post(f"{F}/transactions", json={**body, "amount_minor": amount, **extra})
    assert response.status_code == 201, response.text
    result: dict[str, Any] = response.json()
    return result


def _summary(api: Any, start: str = "2026-01-01", end: str = "2026-11-30") -> dict[str, Any]:
    response = api.get(f"{F}/summary", params={"start": start, "end": end})
    assert response.status_code == 200, response.text
    result: dict[str, Any] = response.json()
    return result


def _contact(api: Any, name: str) -> dict[str, Any]:
    response = api.post("/api/v1/crm/contacts", json={"full_name": name})
    assert response.status_code == 201, response.text
    result: dict[str, Any] = response.json()
    return result


def _invoice(api: Any, contact_id: str, number: str, **extra: Any) -> dict[str, Any]:
    body = {
        "number": number,
        "contact_id": contact_id,
        "issue_date": "2026-11-01",
        "due_date": "2026-11-15",
        "lines": [
            {"description": "Consulting", "quantity": 3, "unit_amount_minor": 333},
            {"description": "Expenses", "quantity": 1, "unit_amount_minor": 6},
        ],
        "tax_rate_bps": 825,
        **extra,
    }
    response = api.post(f"{F}/invoices", json=body)
    assert response.status_code == 201, response.text
    result: dict[str, Any] = response.json()
    return result


# --- ledger and summary ------------------------------------------------------------


def test_transactions_and_summary_are_exact(acme: dict[str, Any]) -> None:
    api = acme["api"]
    _tx(api, "income", "2026-10-05", 150_000, category="Sales", counterparty="Grace")
    _tx(api, "income", "2026-11-02", 25_050, category="Sales")
    _tx(api, "expense", "2026-11-03", 90_000, category="Rent")
    _tx(api, "expense", "2026-11-04", 1_234, category="Software")
    _tx(api, "income", "2026-11-05", 5_000, currency="EUR")

    summary = _summary(api)
    usd = next(c for c in summary["currencies"] if c["currency"] == "INR")
    assert usd == {
        "currency": "INR",
        "income_minor": 175_050,
        "expense_minor": 91_234,
        "net_minor": 83_816,
        "transaction_count": 4,
    }
    eur = next(c for c in summary["currencies"] if c["currency"] == "EUR")
    assert eur["net_minor"] == 5_000  # never converted or mixed with INR
    months = {(m["month"], m["currency"]): m["net_minor"] for m in summary["months"]}
    assert months[("2026-10-01", "INR")] == 150_000
    assert months[("2026-11-01", "INR")] == 25_050 - 91_234
    assert {
        (c["kind"], c["category"]): c["amount_minor"]
        for c in summary["categories"]
        if c["currency"] == "INR"
    } == {("income", "Sales"): 175_050, ("expense", "Rent"): 90_000, ("expense", "Software"): 1_234}

    october = _summary(api, "2026-10-01", "2026-10-31")
    assert [c["income_minor"] for c in october["currencies"]] == [150_000]

    page = api.get(f"{F}/transactions", params={"q": "grace"}).json()
    assert page["total"] == 1
    assert page["items"][0]["created_by"]["full_name"] == "Olive Owner"
    assert api.get(f"{F}/transactions", params={"kind": "expense"}).json()["total"] == 2
    assert {"Rent", "Sales", "Software", "Uncategorized"} <= set(api.get(f"{F}/categories").json())

    # Validation: future dates, zero amounts and bad periods are refused.
    future = (date.today() + timedelta(days=30)).isoformat()
    bad = {"kind": "income", "occurred_on": future, "description": "x", "amount_minor": 5}
    assert api.post(f"{F}/transactions", json=bad).status_code == 422
    bad["occurred_on"], bad["amount_minor"] = "2026-11-01", 0
    assert api.post(f"{F}/transactions", json=bad).status_code == 422
    reversed_period = {"start": "2026-11-30", "end": "2026-11-01"}
    assert api.get(f"{F}/summary", params=reversed_period).status_code == 422
    long_period = {"start": "2010-01-01", "end": "2026-11-01"}
    assert api.get(f"{F}/summary", params=long_period).status_code == 422


def test_voids_are_admin_only_and_append_only(
    acme: dict[str, Any], make_api: Any, db: Any, migrated_database: str
) -> None:
    api = acme["api"]
    org_id = acme["org"]["id"]
    rent = _tx(api, "expense", "2026-11-03", 90_000, category="Rent")
    _tx(api, "expense", "2026-11-04", 500, category="Rent")

    member = _user(make_api, db, org_id, "member@example.com", "member")
    viewer = _user(make_api, db, org_id, "viewer@example.com", "viewer")
    body = {"kind": "income", "occurred_on": "2026-11-01", "description": "x", "amount_minor": 5}
    assert viewer.post(f"{F}/transactions", json=body).status_code == 403
    assert member.post(f"{F}/transactions", json=body).status_code == 201
    void_url = f"{F}/transactions/{rent['id']}/void"
    assert member.post(void_url, json={"reason": "Duplicate entry"}).status_code == 403
    assert api.post(void_url, json={"reason": "x"}).status_code == 422  # reason too short

    voided = api.post(void_url, json={"reason": "Duplicate entry"})
    assert voided.status_code == 200, voided.text
    assert voided.json()["voided_by"]["full_name"] == "Olive Owner"
    assert voided.json()["void_reason"] == "Duplicate entry"
    again = api.post(void_url, json={"reason": "Duplicate entry"})
    assert again.status_code == 409

    summary = _summary(api)
    assert summary["currencies"][0]["expense_minor"] == 500
    assert summary["voided_excluded"] == 1
    assert api.get(f"{F}/transactions").json()["total"] == 2
    with_voided = api.get(f"{F}/transactions", params={"include_voided": True}).json()
    assert with_voided["total"] == 3

    # The database refuses edits and deletes, and un-voiding, even with direct SQL.
    with psycopg.connect(sync_dsn(migrated_database), autocommit=True) as conn:
        conn.execute("SET ROLE nexus_app")
        conn.execute("SELECT set_config('app.user_id', %s, false)", (acme["user"]["id"],))
        conn.execute("SELECT set_config('app.org_id', %s, false)", (org_id,))
        with pytest.raises(pg_errors.InsufficientPrivilege):
            conn.execute("UPDATE finance_transactions SET amount_minor = 1")
        with pytest.raises(pg_errors.InsufficientPrivilege):
            conn.execute("DELETE FROM finance_transactions")
        cursor = conn.execute(
            "UPDATE finance_transactions SET voided_at = NULL, void_reason = NULL WHERE id = %s",
            (rent["id"],),
        )
        assert cursor.rowcount == 0

    actions = {row[0] for row in db.execute("SELECT action FROM audit_logs").fetchall()}
    assert {"finance.transaction_created", "finance.transaction_voided"} <= actions


# --- CSV import ---------------------------------------------------------------------

CSV = (
    b"Date,Description,Amount,Category,Payee\n"
    b'2026-11-01,Invoice 7,"1,200.00",Sales,Grace\n'
    b"2026-11-02,Hosting,-49.99,Software,Cloud Co\n"
    b"2026-11-03,Coffee,(4.50),,\n"
)


def test_csv_import_preview_commit_and_duplicates(acme: dict[str, Any]) -> None:
    api = acme["api"]
    params = {"filename": "C:\\exports\\bank.csv", "preview": True}
    preview = api.post(f"{F}/imports", params=params, content=CSV)
    assert preview.status_code == 200, preview.text
    body = preview.json()
    assert body["imported"] is False
    assert body["filename"] == "bank.csv"
    assert body["row_count"] == 3
    assert body["income"] == [{"currency": "INR", "amount_minor": 120_000}]
    assert body["expense"] == [{"currency": "INR", "amount_minor": 5_449}]
    assert api.get(f"{F}/transactions").json()["total"] == 0  # preview writes nothing

    params["preview"] = False
    imported = api.post(f"{F}/imports", params=params, content=CSV)
    assert imported.status_code == 200, imported.text
    assert imported.json()["imported"] is True
    page = api.get(f"{F}/transactions").json()
    assert page["total"] == 3
    assert {t["source"] for t in page["items"]} == {"import"}
    assert {t["import_id"] for t in page["items"]} == {imported.json()["import_id"]}
    [batch] = api.get(f"{F}/imports").json()
    assert batch["row_count"] == 3

    duplicate = api.post(f"{F}/imports", params=params, content=CSV)
    assert duplicate.status_code == 409
    assert api.get(f"{F}/transactions").json()["total"] == 3


def test_csv_import_is_all_or_nothing(acme: dict[str, Any], make_api: Any, db: Any) -> None:
    api = acme["api"]
    bad = CSV + b"2026-13-01,Bad date,5\n2026-11-04,Zero,0\n"
    response = api.post(f"{F}/imports", params={"filename": "bad.csv"}, content=bad)
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "invalid_import"
    assert [d["row"] for d in error["details"]] == [5, 6]
    assert api.get(f"{F}/transactions").json()["total"] == 0

    missing = api.post(f"{F}/imports", params={"filename": "x.csv"}, content=b"date,amount\n")
    assert missing.status_code == 422
    too_big = api.post(
        f"{F}/imports", params={"filename": "big.csv"}, content=b"x" * (1024 * 1024 + 10)
    )
    assert too_big.status_code == 413

    viewer = _user(make_api, db, acme["org"]["id"], "viewer@example.com", "viewer")
    assert viewer.post(f"{F}/imports", params={"filename": "a.csv"}, content=CSV).status_code == 403


# --- budgets ------------------------------------------------------------------------


def test_budgets_against_actuals(acme: dict[str, Any], make_api: Any, db: Any) -> None:
    api = acme["api"]
    _tx(api, "expense", "2026-11-03", 90_000, category="Rent")
    _tx(api, "expense", "2026-11-20", 15_000, category="Rent")
    _tx(api, "expense", "2026-11-04", 2_500, category="Software")
    _tx(api, "expense", "2026-10-04", 7_000, category="Software")  # other month
    _tx(api, "income", "2026-11-04", 9_999, category="Rent")  # income is not spending

    set_rent = api.put(
        f"{F}/budgets", json={"category": "Rent", "month": "2026-11-17", "amount_minor": 100_000}
    )
    assert set_rent.status_code == 200, set_rent.text
    assert set_rent.json() == {
        "id": set_rent.json()["id"],
        "category": "Rent",
        "currency": "INR",
        "budget_minor": 100_000,
        "actual_minor": 105_000,
        "remaining_minor": -5_000,
        "used_bps": 10_500,
    }
    # Setting it again updates the same budget.
    again = api.put(
        f"{F}/budgets", json={"category": "Rent", "month": "2026-11-01", "amount_minor": 120_000}
    )
    assert again.json()["id"] == set_rent.json()["id"]
    assert again.json()["remaining_minor"] == 15_000

    status = api.get(f"{F}/budgets", params={"month": "2026-11-09"}).json()
    assert status["month"] == "2026-11-01"
    lines = {line["category"]: line for line in status["lines"]}
    assert lines["Software"]["budget_minor"] is None  # unbudgeted spending is still shown
    assert lines["Software"]["actual_minor"] == 2_500

    member = _user(make_api, db, acme["org"]["id"], "member@example.com", "member")
    budget = {"category": "Ads", "month": "2026-11-01", "amount_minor": 1}
    assert member.put(f"{F}/budgets", json=budget).status_code == 403
    assert member.delete(f"{F}/budgets/{set_rent.json()['id']}").status_code == 403
    assert api.delete(f"{F}/budgets/{set_rent.json()['id']}").status_code == 204
    status = api.get(f"{F}/budgets", params={"month": "2026-11-01"}).json()
    assert all(line["budget_minor"] is None for line in status["lines"])


# --- invoices -----------------------------------------------------------------------


def test_invoice_lifecycle_and_payment(acme: dict[str, Any], make_api: Any, db: Any) -> None:
    api = acme["api"]
    grace = _contact(api, "Grace Hopper")
    invoice = _invoice(api, grace["id"], "INV-001")
    assert invoice["status"] == "draft"
    assert [line["amount_minor"] for line in invoice["lines"]] == [999, 6]
    assert (invoice["subtotal_minor"], invoice["tax_minor"], invoice["total_minor"]) == (
        1005,
        83,
        1088,
    )
    assert invoice["contact"]["full_name"] == "Grace Hopper"

    assert (
        api.post(f"{F}/invoices", json={**_body(grace["id"]), "number": "INV-001"}).status_code
        == 409
    )
    bad_dates = {**_body(grace["id"]), "number": "INV-X", "due_date": "2026-10-01"}
    assert api.post(f"{F}/invoices", json=bad_dates).status_code == 422

    edited = api.patch(f"{F}/invoices/{invoice['id']}", json={"tax_rate_bps": 0})
    assert edited.status_code == 200
    assert edited.json()["total_minor"] == 1005
    edited = api.patch(
        f"{F}/invoices/{invoice['id']}",
        json={"lines": [{"description": "Retainer", "unit_amount_minor": 50_000}]},
    )
    assert edited.json()["total_minor"] == 50_000

    sent = api.post(f"{F}/invoices/{invoice['id']}/sent")
    assert sent.status_code == 200
    assert sent.json()["status"] == "sent"
    assert sent.json()["overdue"] is True  # due 2026-11-15
    assert api.patch(f"{F}/invoices/{invoice['id']}", json={"notes": "x"}).status_code == 409
    receivables = api.get(f"{F}/receivables").json()
    assert receivables["outstanding_count"] == 1
    assert receivables["overdue"] == [{"currency": "INR", "amount_minor": 50_000}]

    paid = api.post(f"{F}/invoices/{invoice['id']}/payment", json={"paid_on": "2026-11-20"})
    assert paid.status_code == 200, paid.text
    assert paid.json()["status"] == "paid"
    assert paid.json()["overdue"] is False
    payment_id = paid.json()["payment_transaction_id"]
    [payment] = api.get(f"{F}/transactions").json()["items"]
    assert payment["id"] == payment_id
    assert payment["amount_minor"] == 50_000
    assert payment["source"] == "invoice"
    assert payment["counterparty"] == "Grace Hopper"
    assert payment["category"] == "Sales"
    assert api.get(f"{F}/receivables").json()["outstanding_count"] == 0
    again = api.post(f"{F}/invoices/{invoice['id']}/payment", json={"paid_on": "2026-11-20"})
    assert again.status_code == 409
    assert api.post(f"{F}/invoices/{invoice['id']}/void").status_code == 409

    # Reversing the payment (admin void) makes the invoice unpaid again.
    reversed_payment = api.post(
        f"{F}/transactions/{payment_id}/void", json={"reason": "Payment bounced"}
    )
    assert reversed_payment.status_code == 200, reversed_payment.text
    reopened = api.get(f"{F}/invoices/{invoice['id']}").json()
    assert reopened["status"] == "sent"
    assert reopened["paid_on"] is None
    assert reopened["payment_transaction_id"] is None
    repaid = api.post(f"{F}/invoices/{invoice['id']}/payment", json={"paid_on": "2026-11-25"})
    assert repaid.status_code == 200, repaid.text
    assert _summary(api)["currencies"][0]["income_minor"] == 50_000  # counted once

    # A contact with invoices cannot be deleted; drafts can be deleted by admins only.
    assert api.delete(f"/api/v1/crm/contacts/{grace['id']}").status_code == 409
    draft = _invoice(api, grace["id"], "INV-002")
    member = _user(make_api, db, acme["org"]["id"], "member@example.com", "member")
    assert member.delete(f"{F}/invoices/{draft['id']}").status_code == 403
    assert api.delete(f"{F}/invoices/{invoice['id']}").status_code == 409
    assert api.delete(f"{F}/invoices/{draft['id']}").status_code == 204
    third = _invoice(api, grace["id"], "INV-003")
    assert member.post(f"{F}/invoices/{third['id']}/void").json()["status"] == "void"
    assert [i["number"] for i in api.get(f"{F}/invoices", params={"status": "void"}).json()] == [
        "INV-003"
    ]

    actions = {row[0] for row in db.execute("SELECT action FROM audit_logs").fetchall()}
    assert {
        "finance.invoice_created",
        "finance.invoice_updated",
        "finance.invoice_sent",
        "finance.invoice_paid",
        "finance.invoice_voided",
        "finance.invoice_deleted",
    } <= actions


def _body(contact_id: str) -> dict[str, Any]:
    return {
        "contact_id": contact_id,
        "issue_date": "2026-11-01",
        "due_date": "2026-11-15",
        "lines": [{"description": "Work", "unit_amount_minor": 100}],
    }


# --- isolation ----------------------------------------------------------------------


def test_finance_is_isolated_per_organization(acme: dict[str, Any], make_api: Any) -> None:
    api = acme["api"]
    secret = _tx(api, "income", "2026-11-01", 999_999)
    grace = _contact(api, "Grace Hopper")
    invoice = _invoice(api, grace["id"], "INV-001")
    api.put(f"{F}/budgets", json={"category": "Rent", "month": "2026-11-01", "amount_minor": 5})

    other = make_api(model_provider=ScriptedProvider([]))
    register(other, "rival@example.com")
    rival = create_org(other, "Rival")
    other.headers["X-Organization-ID"] = rival["id"]
    assert other.get(f"{F}/transactions").json()["total"] == 0
    assert _summary(other)["currencies"] == []
    assert other.get(f"{F}/budgets", params={"month": "2026-11-01"}).json()["lines"] == []
    assert other.get(f"{F}/invoices").json() == []
    assert other.get(f"{F}/invoices/{invoice['id']}").status_code == 404
    assert other.post(f"{F}/invoices/{invoice['id']}/sent").status_code == 404
    void = other.post(f"{F}/transactions/{secret['id']}/void", json={"reason": "steal"})
    assert void.status_code == 404
    # Another organization's contact cannot be invoiced.
    stolen = other.post(f"{F}/invoices", json={**_body(grace["id"]), "number": "R-1"})
    assert stolen.status_code == 404
    # The same file and invoice number are fine in another organization.
    assert other.post(f"{F}/imports", params={"filename": "a.csv"}, content=CSV).status_code == 200
    own = _contact(other, "Rival Customer")
    _invoice(other, own["id"], "INV-001")

    other.headers["X-Organization-ID"] = acme["org"]["id"]
    assert other.get(f"{F}/transactions").status_code in (403, 404)


# --- agent tools --------------------------------------------------------------------


def _tool_results(provider: ScriptedProvider) -> list[dict[str, Any]]:
    return [
        block
        for message in provider.requests[-1].messages
        if message["role"] == "user" and isinstance(message["content"], list)
        for block in message["content"]
        if block.get("type") == "tool_result"
    ]


def test_finance_agent_reads_exact_figures(acme: dict[str, Any], api_settings: Settings) -> None:
    api = acme["api"]
    _tx(api, "income", "2026-11-02", 123_450, category="Sales", description="Big sale")
    _tx(api, "expense", "2026-11-03", 90_000, category="Rent")
    _tx(api, "income", "2026-11-04", 1_500, currency="JPY")
    api.put(
        f"{F}/budgets", json={"category": "Rent", "month": "2026-11-01", "amount_minor": 80_000}
    )
    grace = _contact(api, "Grace Hopper")
    invoice = _invoice(api, grace["id"], "INV-001")
    api.post(f"{F}/invoices/{invoice['id']}/sent")

    agent = api.post(
        "/api/v1/agents",
        json={
            "name": "Books",
            "config": {
                "instructions": "Explain the organization's finances from recorded figures.",
                "model_id": "claude-opus-5-5",
                "effort": "low",
                "tools": [
                    "finance.summary",
                    "finance.budget_status",
                    "finance.list_transactions",
                    "finance.receivables",
                ],
            },
        },
    )
    assert agent.status_code == 201, agent.text
    api.post("/api/v1/tasks", json={"input": "How was November?", "agent_id": agent.json()["id"]})
    provider = ScriptedProvider(
        [
            call_tool("finance__summary", {"start": "2026-11-01", "end": "2026-11-30"}, "t1"),
            call_tool("finance__budget_status", {"month": "2026-11-01"}, "t2"),
            call_tool("finance__list_transactions", {"query": "big", "start": "2026-11-01"}, "t3"),
            call_tool("finance__receivables", {}, "t4"),
            call_tool("finance__summary", {"start": "2026-11-30", "end": "2026-11-01"}, "t5"),
            answer("November net was 334.50 INR."),
        ]
    )
    assert run_worker_once(api_settings, provider) == "succeeded"
    results = _tool_results(provider)
    assert [r["is_error"] for r in results] == [False, False, False, False, True]
    summary, budgets, transactions, receivables, _bad = (r["content"] for r in results)
    assert "1234.50 INR" in summary
    assert "900.00 INR" in summary
    assert "334.50 INR" in summary
    assert "1500 JPY" in summary  # zero-decimal currency, not 15.00
    assert "do not estimate" in summary
    assert "-100.00 INR" in budgets  # 800 budget, 900 spent
    assert "112.50" in budgets  # percent used
    assert "Big sale" in transactions
    assert "Rent" not in transactions
    assert "10.88 INR" in receivables

    # Agents have no tools that write financial records.
    catalog = api.get("/api/v1/ai/catalog").json()
    tools = {t["name"]: t["level"] for t in catalog["tools"]}
    finance_tools = {name for name in tools if name.startswith("finance.")}
    assert {tools[name] for name in finance_tools} == {0}
    assert finance_tools == {
        "finance.summary",
        "finance.budget_status",
        "finance.list_transactions",
        "finance.receivables",
    }
