"""Exact money handling: integer minor units with an ISO 4217 currency.

Amounts are never floats. Parsing and formatting use each currency's real
minor-unit exponent (2 for USD, 0 for JPY, 3 for KWD).
"""

import re

_ZERO_DECIMAL = frozenset(
    [
        "BIF",
        "CLP",
        "DJF",
        "GNF",
        "ISK",
        "JPY",
        "KMF",
        "KRW",
        "PYG",
        "RWF",
        "UGX",
        "UYI",
        "VND",
        "VUV",
        "XAF",
        "XOF",
        "XPF",
    ]
)
_THREE_DECIMAL = frozenset(["BHD", "IQD", "JOD", "KWD", "LYD", "OMR", "TND"])
CURRENCY_PATTERN = re.compile(r"^[A-Z]{3}$")
MAX_AMOUNT_MINOR = 10_000_000_000_000
_DECIMAL = re.compile(r"^(-)?(\d+)(?:\.(\d*))?$")


def minor_unit_exponent(currency: str) -> int:
    if currency in _ZERO_DECIMAL:
        return 0
    if currency in _THREE_DECIMAL:
        return 3
    return 2


def format_minor(amount_minor: int, currency: str) -> str:
    """Exact decimal string, e.g. 123450 USD -> "1234.50", -5 USD -> "-0.05"."""
    sign = "-" if amount_minor < 0 else ""
    amount = abs(amount_minor)
    exponent = minor_unit_exponent(currency)
    if exponent == 0:
        return f"{sign}{amount}"
    whole, fraction = divmod(amount, 10**exponent)
    return f"{sign}{whole}.{fraction:0{exponent}d}"


def parse_decimal(text: str, currency: str) -> int | None:
    """Parse "1,234.50" / "-12" / "(12.00)" into signed minor units, or None if it is not
    a plain amount with at most the currency's number of decimals."""
    cleaned = text.strip().replace(",", "").replace(" ", "")
    for symbol in "$€£¥₹":
        cleaned = cleaned.replace(symbol, "")
    negative = False
    if cleaned.startswith("(") and cleaned.endswith(")"):
        negative, cleaned = True, cleaned[1:-1]
    match = _DECIMAL.match(cleaned)
    if not match:
        return None
    exponent = minor_unit_exponent(currency)
    fraction = match.group(3) or ""
    if len(fraction) > exponent:
        return None
    value: int = int(match.group(2)) * 10**exponent + int(fraction.ljust(exponent, "0") or "0")
    if value > MAX_AMOUNT_MINOR:
        return None
    return -value if (negative or match.group(1)) else value


def apply_rate_bps(amount_minor: int, rate_bps: int) -> int:
    """``amount * rate`` with the rate in basis points, rounded half up to a minor unit."""
    return (amount_minor * rate_bps + 5_000) // 10_000
