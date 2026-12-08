from decimal import Decimal

import pytest

from app.core.fx import convert_minor, invert


def test_converts_between_minor_units_exactly() -> None:
    assert convert_minor(10_000, "EUR", "USD", Decimal("1.0825")) == 10_825  # 100.00 EUR
    assert convert_minor(1_000, "USD", "JPY", Decimal("151.37")) == 1514  # 10.00 USD -> ¥1514
    assert convert_minor(1514, "JPY", "USD", Decimal("0.0066")) == 999  # ¥1514 -> 9.99 USD
    assert convert_minor(12_345, "KWD", "USD", Decimal("3.25")) == 4012  # 12.345 KWD
    assert convert_minor(-10_000, "EUR", "USD", Decimal("1.0825")) == -10_825


def test_rounds_half_to_even_once() -> None:
    assert convert_minor(1, "USD", "EUR", Decimal("0.5")) == 0  # 0.005 -> 0.00
    assert convert_minor(3, "USD", "EUR", Decimal("0.5")) == 2  # 0.015 -> 0.02


def test_invert_and_reject_bad_rates() -> None:
    assert invert(Decimal("1.25")) == Decimal("0.8")
    with pytest.raises(ValueError, match="positive"):
        convert_minor(100, "USD", "EUR", Decimal(0))
