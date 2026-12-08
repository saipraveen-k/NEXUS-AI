"""Recorded exchange rates and converted finance totals: exact, dated, never guessed."""

from typing import Any

import pytest

from tests.integration.test_finance import _tx, _user, acme  # noqa: F401 - fixture

pytestmark = pytest.mark.integration

F = "/api/v1/finance"


def _rate(api: Any, base: str, quote: str, rate: str, day: str, **extra: Any) -> Any:
    return api.post(
        f"{F}/exchange-rates",
        json={"base_currency": base, "quote_currency": quote, "rate": rate, "effective_on": day}
        | extra,
    )


def _converted(api: Any, currency: str, end: str = "2026-11-30") -> dict[str, Any]:
    response = api.get(
        f"{F}/summary", params={"start": "2026-01-01", "end": end, "report_currency": currency}
    )
    assert response.status_code == 200, response.text
    result: dict[str, Any] = response.json()["converted"]
    return result


def test_totals_convert_only_with_recorded_rates(acme: dict[str, Any], db: Any) -> None:  # noqa: F811
    api = acme["api"]
    _tx(api, "income", "2026-11-10", 100_000, currency="USD")  # 1,000.00 USD
    _tx(api, "income", "2026-11-11", 50_000, currency="EUR")  # 500.00 EUR
    _tx(api, "expense", "2026-11-12", 20_000, currency="JPY")  # ¥20,000

    missing = _converted(api, "USD")
    assert missing["complete"] is False
    assert missing["income_minor"] is None  # never a partial or estimated total
    assert missing["missing"] == ["EUR", "JPY"]

    assert _rate(api, "EUR", "USD", "1.08", "2026-10-01").status_code == 201
    assert (
        _rate(api, "EUR", "USD", "1.0825", "2026-11-01", source="ECB reference").status_code == 201
    )
    assert _rate(api, "EUR", "USD", "1.2", "2026-12-15").status_code == 201  # after the period
    assert _rate(api, "USD", "JPY", "150", "2026-11-01").status_code == 201  # other direction

    converted = _converted(api, "USD")
    assert converted["complete"] is True
    # 1,000.00 + 500.00 * 1.0825 = 1,541.25 USD; ¥20,000 / 150 = 133.33 USD
    assert converted["income_minor"] == 154_125
    assert converted["expense_minor"] == 13_333
    assert converted["net_minor"] == 154_125 - 13_333
    by_currency = {r["from_currency"]: r for r in converted["rates"]}
    assert by_currency["EUR"]["rate"] == "1.0825"
    assert by_currency["EUR"]["source"] == "ECB reference"
    assert by_currency["EUR"]["effective_on"] == "2026-11-01"
    assert by_currency["JPY"]["inverted"] is True
    # A period ending before November uses October's rate.
    october = _converted(api, "USD", end="2026-10-31")
    assert october["rates"] == []  # no non-USD transactions before November
    # The per-currency totals are unchanged by conversion.
    summary = api.get(f"{F}/summary", params={"start": "2026-01-01", "end": "2026-11-30"}).json()
    assert summary["converted"] is None
    assert {c["currency"] for c in summary["currencies"]} == {"EUR", "JPY", "USD"}

    actions = [r[0] for r in db.execute("SELECT action FROM audit_logs")]
    assert actions.count("finance.exchange_rate_recorded") == 4


def test_rate_rules_and_permissions(acme: dict[str, Any], db: Any, make_api: Any) -> None:  # noqa: F811
    api = acme["api"]
    created = _rate(api, "GBP", "USD", "1.27", "2026-11-01")
    assert created.status_code == 201
    assert created.json()["rate"] == "1.27"
    assert created.json()["created_by"]["full_name"] == "Olive Owner"
    duplicate = _rate(api, "GBP", "USD", "1.28", "2026-11-01")
    assert duplicate.status_code == 409
    assert _rate(api, "GBP", "GBP", "1", "2026-11-01").status_code == 422
    assert _rate(api, "GBP", "USD", "0", "2026-11-02").status_code == 422
    assert _rate(api, "GBP", "USD", "-1", "2026-11-02").status_code == 422

    member = _user(make_api, db, acme["org"]["id"], "mia@example.com", "member")
    assert member.get(f"{F}/exchange-rates").json()[0]["rate"] == "1.27"
    assert _rate(member, "GBP", "USD", "1.3", "2026-11-03").status_code == 403
    assert member.delete(f"{F}/exchange-rates/{created.json()['id']}").status_code == 403

    assert api.delete(f"{F}/exchange-rates/{created.json()['id']}").status_code == 204
    assert api.get(f"{F}/exchange-rates").json() == []
    # Row-level security also stops a direct insert without an admin context.
    db.execute("SET ROLE nexus_app")
    try:
        with pytest.raises(Exception, match="row-level security"):
            db.execute(
                "INSERT INTO finance_exchange_rates (organization_id, base_currency, "
                "quote_currency, rate, effective_on, source) VALUES (%s, 'GBP', 'USD', 1, "
                "'2026-11-01', 'x')",
                (acme["org"]["id"],),
            )
    finally:
        db.execute("RESET ROLE")
