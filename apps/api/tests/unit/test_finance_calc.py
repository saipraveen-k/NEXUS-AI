"""Deterministic finance calculations: invoice totals and CSV parsing."""

from datetime import date, timedelta

import pytest

from app.models.finance import EntryKind
from app.schemas.finance import InvoiceLineIn
from app.services.finance import (
    ImportFileError,
    ImportTooLargeError,
    InvalidFinanceInputError,
    compute_lines,
    parse_csv,
)


def _line(quantity: int, unit: int) -> InvoiceLineIn:
    return InvoiceLineIn(description="Item", quantity=quantity, unit_amount_minor=unit)


def test_invoice_totals_are_exact() -> None:
    lines, subtotal, tax, total = compute_lines([_line(3, 333), _line(1, 6)], 825)
    assert [line.amount_minor for line in lines] == [999, 6]
    assert subtotal == 1005
    assert tax == 83  # 82.9125 rounded half up
    assert total == 1088


def test_tax_rounds_half_up_once_on_the_subtotal() -> None:
    # 100 * 0.5% = 0.5 -> 1; per-line rounding of 2 x 50 (0.25 each) would give 0.
    assert compute_lines([_line(1, 50), _line(1, 50)], 50)[2] == 1
    assert compute_lines([_line(1, 149)], 50)[2] == 1  # 0.745 -> 1
    assert compute_lines([_line(1, 99)], 50)[2] == 0  # 0.495 -> 0
    assert compute_lines([_line(2, 0)], 2_000)[1:] == (0, 0, 0)


def test_invoice_total_limit() -> None:
    with pytest.raises(InvalidFinanceInputError):
        compute_lines([_line(1_000_000, 10**12)], 0)


def test_csv_signs_types_aliases_and_currencies() -> None:
    raw = (
        b"Transaction Date;Memo;Amount;Currency;Payee;Category\n"
        b'2026-11-02;Consulting;"1,234.50";EUR;Acme;Sales\n'
        b"2026-11-03;Rent;-900.00;USD;Landlord;Rent\n"
        b"2026-11-04;Office snacks;(12.30);USD;;\n"
        b"2026-11-05;Tokyo license;-1,500;JPY;;Software\n"
        b";;;;;\n"
    )
    rows, errors = parse_csv(raw, default_currency="USD")
    assert errors == []
    assert [(r.kind, r.amount_minor, r.currency) for r in rows] == [
        (EntryKind.INCOME, 123450, "EUR"),
        (EntryKind.EXPENSE, 90000, "USD"),
        (EntryKind.EXPENSE, 1230, "USD"),
        (EntryKind.EXPENSE, 1500, "JPY"),
    ]
    assert rows[0].counterparty == "Acme"
    assert rows[2].category == "Uncategorized"
    assert rows[2].counterparty is None


def test_csv_rejects_ambiguous_decimal_commas() -> None:
    # "1.234,50" is never silently read as 1.23450 or 123450: the row is refused.
    raw = b'date;description;amount\n2026-11-02;Consulting;"1.234,50"\n'
    rows, errors = parse_csv(raw, default_currency="EUR")
    assert rows == []
    assert [e.row for e in errors] == [2]


def test_csv_type_column() -> None:
    raw = b"date,description,amount,type\n2026-11-01,Refund,10.00,credit\n2026-11-01,Ads,5,debit\n"
    rows, errors = parse_csv(raw, default_currency="GBP")
    assert errors == []
    assert [(r.kind, r.amount_minor, r.currency) for r in rows] == [
        (EntryKind.INCOME, 1000, "GBP"),
        (EntryKind.EXPENSE, 500, "GBP"),
    ]


def test_csv_reports_every_bad_row() -> None:
    future = (date.today() + timedelta(days=30)).isoformat()
    raw = (
        "date,description,amount,type,currency\n"
        "2026-11-01,Fine,10.00,,\n"
        "11/02/2026,US date,10.00,,\n"
        f"{future},Future,10.00,,\n"
        "2026-11-03,Zero,0,,\n"
        "2026-11-04,Too precise,1.234,,\n"
        "2026-11-05,Neg with type,-5,expense,\n"
        "2026-11-06,Bad type,5,transfer,\n"
        "2026-11-07,Bad currency,5,,DOLLARS\n"
        "2026-11-08,,5,,\n"
    ).encode()
    rows, errors = parse_csv(raw, default_currency="USD")
    assert len(rows) == 1
    assert [e.row for e in errors] == [3, 4, 5, 6, 7, 8, 9, 10]
    assert "YYYY-MM-DD" in errors[0].message
    assert "future" in errors[1].message
    assert "description" in errors[7].message


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        (b"", "empty"),
        (b"date,amount\n2026-11-01,5\n", "Missing: description"),
        (b"date,description,amount\n", "no transactions"),
        ("date,description,amount\n2026-11-01,caf\xe9,5\n".encode("latin-1"), "UTF-8"),
    ],
)
def test_csv_file_errors(raw: bytes, message: str) -> None:
    with pytest.raises(ImportFileError) as exc:
        parse_csv(raw, default_currency="USD")
    assert message in exc.value.message


def test_csv_size_limit() -> None:
    with pytest.raises(ImportTooLargeError):
        parse_csv(b"x" * (1024 * 1024 + 1), default_currency="USD")
