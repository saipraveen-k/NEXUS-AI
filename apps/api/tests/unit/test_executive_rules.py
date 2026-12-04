"""Executive: period defaults, fact digest and the unverified-number check."""

from datetime import date

import pytest

from app.services import executive
from app.services.finance import InvalidFinanceInputError

SHEET = (
    "Period: 2026-12-01 to 2026-12-04.\n"
    "- USD: income 500.00, expenses 800.00, net -300.00, 2 transaction(s)\n"
    "- Open deals: 12, value USD 1,250.50\n"
    "- Tasks succeeded 40, success rate 66.66%"
)


def test_numbers_must_come_from_the_fact_sheet() -> None:
    narrative = (
        "1. Net was -300.00 on 500.00 of income.\n"
        "2. There are 12 open deals worth 1250.5 (USD 1,250.50); success rate 66.66%.\n"
        "3. Next quarter revenue should reach 4,200.00, about 15% growth, in 2027."
    )
    # Formatting differences (commas, trailing zeros) don't matter; single digits are skipped.
    assert executive.unverified_numbers(narrative, SHEET) == ["4,200.00", "15", "2027"]
    assert executive.unverified_numbers("All figures are in the sheet: 800.00.", SHEET) == []


def test_period_defaults_to_month_to_date_and_is_bounded() -> None:
    start, end = executive.resolve_period(None, date(2026, 3, 17))
    assert (start, end) == (date(2026, 3, 1), date(2026, 3, 17))
    with pytest.raises(InvalidFinanceInputError):
        executive.resolve_period(date(2026, 3, 2), date(2026, 3, 1))
    with pytest.raises(InvalidFinanceInputError):
        executive.resolve_period(date(2019, 1, 1), date(2026, 3, 1))


def test_digest_is_stable_and_detects_changes() -> None:
    facts = {"b": [1, 2], "a": {"x": "é"}}
    same = {"a": {"x": "é"}, "b": [1, 2]}
    digest = executive.facts_digest(facts)
    assert len(digest) == 64
    assert executive.facts_digest(same) == digest  # key order doesn't matter
    assert executive.facts_digest({**facts, "b": [1, 3]}) != digest
