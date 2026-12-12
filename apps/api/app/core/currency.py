"""Rupee display of AI costs.

Providers price in US dollars, so amounts are stored and budgeted in dollars. This is the
fixed rate used to show them; the web app's copy is in ``src/lib/ai-cost.ts``.
"""

from decimal import Decimal

USD_TO_INR = Decimal(93)


def rupees(usd: Decimal | None) -> str:
    if usd is None:
        return "an unknown amount"
    return f"₹{(usd * USD_TO_INR).quantize(Decimal('0.0001'))}"
