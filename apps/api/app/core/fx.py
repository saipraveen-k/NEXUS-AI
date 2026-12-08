"""Currency conversion with recorded rates, exactly.

Amounts are integer minor units. A conversion computes in ``Decimal`` (never float) and
rounds once, half to even, to the target currency's minor unit. Rates come only from what
an organization recorded; nothing here fetches or estimates a rate.
"""

from decimal import ROUND_HALF_EVEN, Decimal, localcontext

from app.core.money import minor_unit_exponent


def convert_minor(amount_minor: int, from_currency: str, to_currency: str, rate: Decimal) -> int:
    """``amount`` in ``from_currency`` times ``rate`` (1 from = rate to), in ``to_currency``
    minor units."""
    if rate <= 0:
        raise ValueError("Exchange rates must be positive.")
    with localcontext() as ctx:
        ctx.prec = 60
        major = Decimal(amount_minor).scaleb(-minor_unit_exponent(from_currency))
        converted = (major * rate).scaleb(minor_unit_exponent(to_currency))
        return int(converted.quantize(Decimal(1), rounding=ROUND_HALF_EVEN))


def invert(rate: Decimal) -> Decimal:
    """The opposite direction's rate, to 18 significant digits (more than any rate entered)."""
    with localcontext() as ctx:
        ctx.prec = 18
        return Decimal(1) / rate
