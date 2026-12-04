"""HubSpot and QuickBooks: connect flows and admin-started imports into the CRM and the
Finance ledger. Provider APIs are simulated with a mock HTTP transport; nothing here reaches
HubSpot or Intuit."""

import base64
import json
from collections.abc import Iterator
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any
from urllib.parse import parse_qs, urlsplit

import httpx2
import pytest
from pydantic import SecretStr

from app.integrations import oauth
from tests.integration.helpers import add_member, create_org, register
from tests.integration.test_runtime import ScriptedProvider

pytestmark = pytest.mark.integration

INTEGRATIONS = "/api/v1/integrations"
CREDS: dict[str, object] = {
    "hubspot_client_id": "hub-client",
    "hubspot_client_secret": SecretStr("hub-secret"),
    "quickbooks_client_id": "qb-client",
    "quickbooks_client_secret": SecretStr("qb-secret"),
}
QB_API = "https://sandbox-quickbooks.api.intuit.com/v3/company/9130"
NOVEMBER = {"start": "2026-11-01", "end": "2026-11-30"}


def _contact(hub_id: str, **props: Any) -> dict[str, Any]:
    return {"id": hub_id, "properties": props}


def _deal(hub_id: str, contacts: list[str], **props: Any) -> dict[str, Any]:
    deal: dict[str, Any] = {"id": hub_id, "properties": props}
    if contacts:
        deal["associations"] = {"contacts": {"results": [{"id": c} for c in contacts]}}
    return deal


@dataclass
class FakeCrmBooks:
    """HubSpot and QuickBooks Online as seen over HTTP. Records every request."""

    requests: list[httpx2.Request] = field(default_factory=list)
    counter: int = 0
    fail_deals: bool = False
    contacts: list[list[dict[str, Any]]] = field(
        default_factory=lambda: [
            [
                _contact(
                    "c1",
                    firstname="Grace",
                    lastname="Hopper",
                    email="GRACE@navy.example.com",
                    phone="+1 555 0100",
                    company="US Navy",
                    lifecyclestage="customer",
                ),
                _contact(
                    "c2",
                    firstname="Ada",
                    email="ada@analytical.example",
                    phone="+44 20 0000",
                    company="Somewhere Else",
                ),
            ],
            [_contact("c3", lifecyclestage="lead")],  # no name, no email
        ]
    )
    deals: list[dict[str, Any]] = field(
        default_factory=lambda: [
            _deal(
                "d1",
                ["c1"],
                dealname="Navy renewal",
                amount="1234.5000",
                deal_currency_code="",
                dealstage="closedwon",
                closedate="2026-11-20T10:00:00.000Z",
            ),
            _deal(
                "d2",
                ["c9", "c2"],
                dealname="Engine pilot",
                amount="99.99",
                deal_currency_code="USD",
                dealstage="custom-stage-7",
                hs_is_closed="false",
            ),
            _deal("d3", [], dealname="Orphan", amount="10", dealstage="qualifiedtobuy"),
        ]
    )
    qb: dict[str, list[dict[str, Any]]] = field(
        default_factory=lambda: {
            "Payment": [
                {
                    "Id": "1",
                    "TotalAmt": Decimal("1234.57"),
                    "TxnDate": "2026-11-03",
                    "CustomerRef": {"name": "US Navy"},
                    "PaymentRefNum": "PAY-1",
                }
            ],
            "SalesReceipt": [
                {"Id": "7", "TotalAmt": 0, "TxnDate": "2026-11-04"},
                {
                    "Id": "8",
                    "TotalAmt": Decimal("50.10"),
                    "TxnDate": "2026-11-05",
                    "CurrencyRef": {"value": "EUR"},
                    "DocNumber": "SR-8",
                },
            ],
            "Purchase": [
                {
                    "Id": "3",
                    "TotalAmt": Decimal("75.25"),
                    "TxnDate": "2026-11-06",
                    "EntityRef": {"name": "Linear"},
                    "Line": [
                        {"AccountBasedExpenseLineDetail": {"AccountRef": {"name": "Software"}}}
                    ],
                },
                {"Id": "4", "TotalAmt": Decimal("20"), "TxnDate": "2026-11-07", "Credit": True},
            ],
        }
    )

    def _token(self, request: httpx2.Request, prefix: str) -> httpx2.Response:
        form = parse_qs(request.content.decode())
        if form["grant_type"] == ["refresh_token"]:
            self.counter += 1
            return httpx2.Response(
                200,
                json={
                    "access_token": f"{prefix}-access-{self.counter}",
                    "refresh_token": f"{prefix}-refresh-{self.counter}",
                    "expires_in": 3600,
                },
            )
        return httpx2.Response(
            200,
            json={
                "access_token": f"{prefix}-access-0",
                "refresh_token": f"{prefix}-refresh-0",
                "expires_in": 3600,
            },
        )

    def handle(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        url = str(request.url)
        path = urlsplit(url).path
        query = parse_qs(urlsplit(url).query)
        if url == oauth.HUBSPOT.token_url:
            return self._token(request, "h")
        if url.startswith("https://api.hubapi.com/oauth/v1/access-tokens/"):
            return httpx2.Response(
                200,
                json={
                    "hub_id": 42,
                    "hub_domain": "acme.hubspot.com",
                    "scopes": list(oauth.HUBSPOT.scopes),
                },
            )
        if url.startswith("https://api.hubapi.com/oauth/v1/refresh-tokens/"):
            return httpx2.Response(204)
        if path == "/account-info/v3/details":
            return httpx2.Response(200, json={"companyCurrency": "EUR"})
        if path == "/crm/v3/objects/contacts":
            page = int(query.get("after", ["0"])[0])
            body: dict[str, Any] = {"results": self.contacts[page]}
            if page + 1 < len(self.contacts):
                body["paging"] = {"next": {"after": str(page + 1)}}
            return httpx2.Response(200, json=body)
        if path == "/crm/v3/objects/deals":
            if self.fail_deals:
                return httpx2.Response(500, json={"status": "error"})
            return httpx2.Response(200, json={"results": self.deals})

        if url == oauth.QUICKBOOKS.token_url:
            expected = base64.b64encode(b"qb-client:qb-secret").decode()
            if request.headers.get("Authorization") != f"Basic {expected}":
                return httpx2.Response(401, json={"error": "invalid_client"})
            return self._token(request, "q")
        if url == oauth.QUICKBOOKS.revoke_url:
            return httpx2.Response(200)
        if url == f"{QB_API}/companyinfo/9130":
            return httpx2.Response(200, json={"CompanyInfo": {"CompanyName": "Acme Books"}})
        if path == "/v3/company/9130/preferences":
            return httpx2.Response(
                200,
                json={"Preferences": {"CurrencyPrefs": {"HomeCurrency": {"value": "USD"}}}},
            )
        if path == "/v3/company/9130/query":
            entity = query["query"][0].split()[3]
            rows = self.qb[entity]
            # Raw JSON numbers, exactly as Intuit sends them.
            text = json.dumps({"QueryResponse": {entity: rows}}, default=str)
            for row in rows:
                text = text.replace(
                    f'"TotalAmt": "{row["TotalAmt"]}"', f'"TotalAmt": {row["TotalAmt"]}'
                )
            return httpx2.Response(200, text=text, headers={"Content-Type": "application/json"})
        return httpx2.Response(404, json={"error": "not_found"})

    def sent(self, prefix: str) -> list[httpx2.Request]:
        return [r for r in self.requests if str(r.url).startswith(prefix)]


@pytest.fixture
def fake() -> Iterator[FakeCrmBooks]:
    providers = FakeCrmBooks()
    oauth.set_transport(httpx2.MockTransport(providers.handle))
    yield providers
    oauth.set_transport(None)


@pytest.fixture
def acme(make_api: Any) -> dict[str, Any]:
    api = make_api(model_provider=ScriptedProvider([]), **CREDS)
    user = register(api, "ada@example.com", full_name="Ada Admin")
    org = create_org(api, "Acme")
    api.headers["X-Organization-ID"] = org["id"]
    return {"api": api, "org": org, "user": user}


def _connect(api: Any, provider: str, **extra: str) -> Any:
    started = api.post(f"{INTEGRATIONS}/{provider}/connect")
    assert started.status_code == 200, started.text
    state = parse_qs(urlsplit(started.json()["authorize_url"]).query)["state"][0]
    return api.get(
        f"{INTEGRATIONS}/oauth/{provider}/callback",
        params={"code": "code-1", "state": state, **extra},
        follow_redirects=False,
    )


def _integration(api: Any, key: str) -> dict[str, Any]:
    found: dict[str, Any] = next(i for i in api.get(INTEGRATIONS).json() if i["key"] == key)
    return found


def _sync(api: Any, provider: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
    response = api.post(f"{INTEGRATIONS}/{provider}/sync", json=body)
    assert response.status_code == 200, response.text
    run: dict[str, Any] = response.json()
    return run


def _contacts(db: Any) -> dict[str, dict[str, Any]]:
    rows = db.execute(
        "SELECT external_id, full_name, email, phone, company, stage, source FROM contacts"
    ).fetchall()
    return {
        str(r[0]): dict(
            zip(("name", "email", "phone", "company", "stage", "source"), r[1:], strict=True)
        )
        for r in rows
    }


# --- HubSpot --------------------------------------------------------------------------


def test_hubspot_connect_reads_the_portal(acme: dict[str, Any], fake: FakeCrmBooks) -> None:
    api = acme["api"]
    started = api.post(f"{INTEGRATIONS}/hubspot/connect").json()["authorize_url"]
    assert started.startswith("https://app.hubspot.com/oauth/authorize?")
    assert "crm.objects.deals.read" in parse_qs(urlsplit(started).query)["scope"][0]

    done = _connect(api, "hubspot")
    assert done.headers["location"].endswith("/integrations?connected=hubspot")
    hubspot = _integration(api, "hubspot")
    assert hubspot["status"] == "connected"
    assert hubspot["account_name"] == "acme.hubspot.com"
    token_call = fake.sent(oauth.HUBSPOT.token_url)[0]
    assert "client_secret=hub-secret" in token_call.content.decode()  # body, never the URL
    assert "hub-secret" not in str(token_call.url)


def test_hubspot_import_adds_links_and_never_overwrites(
    acme: dict[str, Any], fake: FakeCrmBooks, db: Any
) -> None:
    api = acme["api"]
    existing = api.post(
        "/api/v1/crm/contacts",
        json={"full_name": "Ada Lovelace", "email": "ada@analytical.example", "company": "AE"},
    )
    assert existing.status_code == 201, existing.text
    _connect(api, "hubspot")

    run = _sync(api, "hubspot")
    assert run["status"] == "succeeded", run
    assert run["started_by"] == "Ada Admin"
    stats = run["stats"]
    assert stats["contacts_created"] == 1
    assert stats["contacts_linked"] == 1
    assert stats["contacts_skipped"] == 1
    assert stats["deals_created"] == 2
    assert stats["deals_skipped_no_contact"] == 1
    assert stats["truncated"] is False

    contacts = _contacts(db)
    grace = contacts["c1"]
    assert grace["name"] == "Grace Hopper"
    assert grace["email"] == "grace@navy.example.com"
    assert grace["stage"] == "customer"
    assert grace["source"] == "hubspot"
    ada = contacts["c2"]
    assert ada["name"] == "Ada Lovelace"  # NEXUS value kept
    assert ada["company"] == "AE"  # never overwritten
    assert ada["phone"] == "+44 20 0000"  # empty field filled
    assert ada["source"] == "manual"

    deals = {
        r[0]: r[1:]
        for r in db.execute(
            "SELECT d.external_id, d.amount_minor, d.currency, d.stage, c.external_id "
            "FROM deals d JOIN contacts c ON c.id = d.contact_id"
        ).fetchall()
    }
    assert deals["d1"] == (123450, "EUR", "won", "c1")  # company currency, exact
    assert deals["d2"] == (9999, "USD", "new", "c2")  # custom open stage -> new
    assert "d3" not in deals

    # A re-import creates nothing and reports what changed in HubSpot instead of applying it.
    fake.deals[0]["properties"]["amount"] = "2000"
    again = _sync(api, "hubspot")["stats"]
    assert again["contacts_created"] == 0
    assert again["contacts_unchanged"] == 2
    assert again["deals_created"] == 0
    assert again["deals_unchanged"] == 1
    assert again["deals_differ_in_hubspot"] == 1
    assert db.execute("SELECT count(*) FROM contacts").fetchone()[0] == 2
    assert db.execute("SELECT amount_minor FROM deals WHERE external_id = 'd1'").fetchone()[0] == (
        123450
    )

    history = api.get(f"{INTEGRATIONS}/hubspot/syncs").json()
    assert [r["status"] for r in history] == ["succeeded", "succeeded"]
    actions = [
        r[0]
        for r in db.execute(
            "SELECT action FROM audit_logs WHERE action = 'integration.imported'"
        ).fetchall()
    ]
    assert len(actions) == 2


def test_failed_import_changes_nothing_and_is_recorded(
    acme: dict[str, Any], fake: FakeCrmBooks, db: Any
) -> None:
    api = acme["api"]
    not_connected = _sync(api, "hubspot")
    assert not_connected["status"] == "failed"
    assert "not connected" in not_connected["error"]

    _connect(api, "hubspot")
    fake.fail_deals = True
    run = _sync(api, "hubspot")
    assert run["status"] == "failed"
    assert run["error"] == "HubSpot answered HTTP 500."
    assert run["stats"] == {}
    # Contacts were read before the deals failed; the run is all-or-nothing.
    assert db.execute("SELECT count(*) FROM contacts").fetchone()[0] == 0
    audit = db.execute(
        "SELECT metadata FROM audit_logs WHERE action = 'integration.import_failed'"
    ).fetchall()
    assert len(audit) == 2
    assert "h-access" not in json.dumps([a[0] for a in audit])


def test_imports_are_admin_only_and_org_scoped(
    acme: dict[str, Any], fake: FakeCrmBooks, make_api: Any, db: Any
) -> None:
    api = acme["api"]
    _connect(api, "hubspot")
    _sync(api, "hubspot")

    member = make_api(model_provider=ScriptedProvider([]), **CREDS)
    member_user = register(member, "mo@example.com")
    add_member(db, organization_id=acme["org"]["id"], user_id=member_user["id"], role="member")
    member.headers["X-Organization-ID"] = acme["org"]["id"]
    assert member.post(f"{INTEGRATIONS}/hubspot/sync").status_code == 403
    assert member.post(f"{INTEGRATIONS}/quickbooks/sync", json=NOVEMBER).status_code == 403
    assert len(member.get(f"{INTEGRATIONS}/hubspot/syncs").json()) == 1
    assert member.get(f"{INTEGRATIONS}/slack/syncs").status_code == 404

    other = make_api(model_provider=ScriptedProvider([]), **CREDS)
    register(other, "eve@example.com")
    other.headers["X-Organization-ID"] = create_org(other, "Globex")["id"]
    assert other.get(f"{INTEGRATIONS}/hubspot/syncs").json() == []
    assert other.get("/api/v1/crm/contacts").json()["total"] == 0
    # Globex has no HubSpot connection of its own, so its import can't use Acme's.
    assert "not connected" in _sync(other, "hubspot")["error"]


# --- QuickBooks -----------------------------------------------------------------------


def test_quickbooks_connect_needs_the_company_id(acme: dict[str, Any], fake: FakeCrmBooks) -> None:
    api = acme["api"]
    assert _connect(api, "quickbooks").headers["location"].endswith("error=provider")
    assert _integration(api, "quickbooks")["status"] == "available"

    done = _connect(api, "quickbooks", realmId="9130")
    assert done.headers["location"].endswith("/integrations?connected=quickbooks")
    quickbooks = _integration(api, "quickbooks")
    assert quickbooks["account_name"] == "Acme Books"
    assert quickbooks["scopes"] == ["com.intuit.quickbooks.accounting"]


def test_quickbooks_import_is_exact_append_only_and_idempotent(
    acme: dict[str, Any], fake: FakeCrmBooks, db: Any
) -> None:
    api = acme["api"]
    _connect(api, "quickbooks", realmId="9130")

    run = _sync(api, "quickbooks", NOVEMBER)
    assert run["status"] == "succeeded", run
    assert run["params"] == NOVEMBER
    stats = run["stats"]
    assert stats["imported"] == 3
    assert stats["skipped_refunds"] == 1
    assert stats["skipped_zero"] == 1
    assert stats["by_type"] == {"Payment": 1, "SalesReceipt": 1, "Purchase": 1}
    queries = [parse_qs(urlsplit(str(r.url)).query) for r in fake.sent(f"{QB_API}/query")]
    assert all(q["minorversion"] == ["75"] for q in queries)
    assert "TxnDate >= '2026-11-01' and TxnDate <= '2026-11-30'" in queries[0]["query"][0]

    rows = {
        r[0]: r[1:]
        for r in db.execute(
            "SELECT external_id, kind, amount_minor, currency, category, counterparty, source "
            "FROM finance_transactions"
        ).fetchall()
    }
    assert rows["Payment:1"] == (
        "income",
        123457,
        "USD",
        "Customer payments",
        "US Navy",
        "quickbooks",
    )
    assert rows["SalesReceipt:8"][1:3] == (5010, "EUR")
    assert rows["Purchase:3"] == ("expense", 7525, "USD", "Software", "Linear", "quickbooks")

    # Voided in NEXUS: a re-import doesn't bring it back. Changed in QuickBooks: reported.
    payment_id = db.execute(
        "SELECT id FROM finance_transactions WHERE external_id = 'Payment:1'"
    ).fetchone()[0]
    voided = api.post(
        f"/api/v1/finance/transactions/{payment_id}/void", json={"reason": "Duplicate"}
    )
    assert voided.status_code == 200, voided.text
    fake.qb["Purchase"][0]["TotalAmt"] = Decimal("80.00")
    again = _sync(api, "quickbooks", NOVEMBER)["stats"]
    assert again["imported"] == 0
    assert again["already_imported"] == 2
    assert again["changed_in_quickbooks"] == 1
    assert db.execute("SELECT count(*) FROM finance_transactions").fetchone()[0] == 3
    assert (
        db.execute(
            "SELECT amount_minor FROM finance_transactions WHERE external_id = 'Purchase:3'"
        ).fetchone()[0]
        == 7525
    )


def test_quickbooks_period_is_checked(acme: dict[str, Any], fake: FakeCrmBooks) -> None:
    api = acme["api"]
    _connect(api, "quickbooks", realmId="9130")
    for body in (
        {"start": "2026-11-30", "end": "2026-11-01"},
        {"start": "2026-11-01", "end": "2099-01-01"},
        {"start": "2025-01-01", "end": "2026-11-30"},
    ):
        response = api.post(f"{INTEGRATIONS}/quickbooks/sync", json=body)
        assert response.status_code == 422, response.text
    assert fake.sent(QB_API + "/query") == []
    assert api.get(f"{INTEGRATIONS}/quickbooks/syncs").json() == []


def test_rotated_refresh_tokens_are_kept(acme: dict[str, Any], fake: FakeCrmBooks, db: Any) -> None:
    api = acme["api"]
    _connect(api, "quickbooks", realmId="9130")
    for expected_refresh in ("q-refresh-0", "q-refresh-1"):
        db.execute("UPDATE integration_connections SET expires_at = now() - interval '1 minute'")
        assert _sync(api, "quickbooks", NOVEMBER)["status"] == "succeeded"
        refresh = [
            parse_qs(r.content.decode())
            for r in fake.sent(oauth.QUICKBOOKS.token_url)
            if "grant_type=refresh_token" in r.content.decode()
        ][-1]
        assert refresh["refresh_token"] == [expected_refresh]
    stored = db.execute(
        "SELECT access_token_encrypted, refresh_token_encrypted FROM integration_connections"
    ).fetchone()
    assert "q-refresh" not in str(stored[0]) + str(stored[1])  # encrypted at rest
    last_query = fake.sent(f"{QB_API}/query")[-1]
    assert last_query.headers["Authorization"] == "Bearer q-access-2"
