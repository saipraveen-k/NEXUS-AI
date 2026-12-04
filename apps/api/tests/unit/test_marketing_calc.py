"""Marketing calculations: content identity for approvals and recorded-result totals."""

from datetime import date

from app.models.marketing import Result, content_hash
from app.services.marketing import totals


def _result(**values: int | str | None) -> Result:
    base: dict[str, object] = {
        "period_start": date(2026, 12, 1),
        "period_end": date(2026, 12, 2),
        "impressions": None,
        "clicks": None,
        "conversions": None,
        "spend_minor": None,
        "currency": "USD",
        "source": "test",
    }
    base.update(values)
    return Result(**base)


def test_content_hash_changes_with_any_field() -> None:
    base = content_hash("email", "Title", "Body")
    assert base == content_hash("email", "Title", "Body")
    assert len(base) == 64
    assert base != content_hash("blog", "Title", "Body")
    assert base != content_hash("email", "Title ", "Body")
    assert base != content_hash("email", "Title", "Body.")
    # Field boundaries matter: moving text between title and body is a change.
    assert content_hash("email", "ab", "c") != content_hash("email", "a", "bc")


def test_totals_keep_unrecorded_measures_empty() -> None:
    empty = totals([])
    assert (empty.entries, empty.impressions, empty.click_through_bps, empty.spend) == (
        0,
        None,
        None,
        [],
    )
    only_conversions = totals([_result(conversions=3)])
    assert only_conversions.impressions is None
    assert only_conversions.conversions == 3
    assert only_conversions.click_through_bps is None


def test_click_through_uses_entries_with_both_measures() -> None:
    result = totals(
        [
            _result(impressions=1_000, clicks=37),
            _result(clicks=500),  # no impressions: excluded from the rate
            _result(impressions=3, clicks=1, spend_minor=999, currency="EUR"),
            _result(spend_minor=1, currency="USD"),
        ]
    )
    assert result.impressions == 1_003
    assert result.clicks == 538
    assert result.click_through_bps == (38 * 10_000) // 1_003
    assert [(s.currency, s.amount_minor) for s in result.spend] == [("EUR", 999), ("USD", 1)]
