"""Model capability registry: what each catalog model can do here, and what it costs.

Identifiers and token limits come from ``app.ai.catalog``. Everything else a routing decision
needs is below, stated per model so nothing is assumed for a whole provider.

* ``quality`` and ``latency`` are operator-set ratings used to rank models. They are not
  benchmark results. Change them here after running ``benchmarks/naie``.
* A capability is true only if this platform can use it through the model's adapter, so image
  input is false everywhere: no adapter sends images yet.
* Prices are list prices with the date they start and where they came from. A missing price is
  ``None`` and is reported as unknown.
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Literal

from app.ai.catalog import MODELS, ModelSpec
from app.ai.provider import TokenUsage
from app.intelligence.types import CostStatus

BillingTier = Literal["free", "paid"]
LatencyClass = Literal["fast", "medium", "slow"]

_MTOK = Decimal(1_000_000)
_MICRO_USD = Decimal("0.000001")

CLAUDE_PRICING = "https://platform.claude.com/docs/en/about-claude/pricing"
GEMINI_PRICING = "https://aistudio.google.com/docs/pricing"
VERIFIED_ON = date(2026, 12, 8)

# Claude web search: $10 per 1,000 searches. The tool definition allows 5 per request.
WEB_SEARCH_USD = Decimal("0.01")
WEB_SEARCH_MAX_USES = 5


@dataclass(frozen=True, slots=True)
class LongPromptPrice:
    """Some models charge more once the prompt passes a size."""

    over_tokens: int
    input: Decimal
    output: Decimal
    cache_read: Decimal


@dataclass(frozen=True, slots=True)
class Price:
    """USD per million tokens."""

    effective_from: date
    input: Decimal
    output: Decimal
    source: str
    cache_read: Decimal | None = None
    cache_write: Decimal | None = None
    long_prompt: LongPromptPrice | None = None


@dataclass(frozen=True, slots=True)
class Cost:
    amount_usd: Decimal | None
    status: CostStatus


@dataclass(frozen=True, slots=True)
class ModelCapability:
    spec: ModelSpec
    quality: int  # 0-100, operator-set
    latency: LatencyClass
    tool_fidelity: int  # 0-100: how completely tool schemas survive the adapter
    prices: tuple[Price, ...]
    function_calling: bool = True
    structured_output: bool = True  # by instruction; no adapter uses a native JSON mode
    vision: bool = False
    web_search: bool = False
    web_fetch: bool = False
    deprecated: bool = False
    verified_on: date = VERIFIED_ON

    @property
    def id(self) -> str:
        return self.spec.id

    @property
    def provider(self) -> str:
        return self.spec.provider

    def price_on(self, day: date) -> Price | None:
        current = [p for p in self.prices if p.effective_from <= day]
        return max(current, key=lambda p: p.effective_from) if current else None


_SPECS = {m.id: m for m in MODELS}
_2026 = date(2026, 1, 1)


def _claude(
    model_id: str,
    quality: int,
    latency: LatencyClass,
    price: tuple[str, str, str],
    long_prompt: LongPromptPrice | None = None,
) -> ModelCapability:
    return ModelCapability(
        spec=_SPECS[model_id],
        quality=quality,
        latency=latency,
        tool_fidelity=100,
        web_search=True,
        web_fetch=True,
        prices=(
            Price(
                effective_from=_2026,
                input=Decimal(price[0]),
                output=Decimal(price[1]),
                cache_read=Decimal(price[2]),
                long_prompt=long_prompt,
                source=CLAUDE_PRICING,
            ),
        ),
    )


def _gemini(
    model_id: str, quality: int, latency: LatencyClass, *prices: tuple[date, str, str]
) -> ModelCapability:
    return ModelCapability(
        spec=_SPECS[model_id],
        quality=quality,
        latency=latency,
        # The adapter drops JSON Schema keywords Gemini rejects (the backend still validates).
        tool_fidelity=85,
        prices=tuple(
            Price(effective_from=day, input=Decimal(i), output=Decimal(o), source=GEMINI_PRICING)
            for day, i, o in prices
        ),
    )


_HAIKU_LONG = LongPromptPrice(100_000, Decimal("0.50"), Decimal("2.50"), Decimal("0.05"))

REGISTRY: dict[str, ModelCapability] = {
    c.id: c
    for c in (
        _claude("claude-haiku-5-5", 64, "fast", ("0.10", "0.50", "0.01"), _HAIKU_LONG),
        _claude("claude-sonnet-5-5", 86, "medium", ("2", "10", "0.10")),
        _claude("claude-opus-5-5", 95, "slow", ("4", "20", "0.20")),
        _claude("claude-fable-5-2", 98, "slow", ("8", "40", "0.20")),
        _gemini("gemini-3.5-flash-lite", 48, "fast", (_2026, "0.30", "2.50")),
        _gemini(
            "gemini-3.6-flash",
            66,
            "fast",
            (_2026, "0.75", "3.75"),
            (date(2027, 1, 1), "1.50", "7.50"),
        ),
        _gemini("gemini-4-hydrogen", 78, "medium", (_2026, "1.50", "7.50")),
    )
}


def billing_tier(provider: str, gemini_tier: BillingTier) -> BillingTier:
    """Claude's API has no free tier. Gemini's depends on the key, so the operator states it."""
    return gemini_tier if provider == "gemini" else "paid"


def today() -> date:
    return datetime.now(UTC).date()


def token_cost(
    capability: ModelCapability,
    usage: TokenUsage,
    *,
    tier: BillingTier,
    web_searches: int = 0,
    day: date | None = None,
) -> Cost:
    """What these tokens cost at list price. Unknown is ``None``, never zero."""
    if tier == "free":
        return Cost(Decimal(0), "free_tier")
    price = capability.price_on(day or today())
    if (
        price is None
        or (usage.cache_read_input_tokens and price.cache_read is None)
        or (usage.cache_creation_input_tokens and price.cache_write is None)
    ):
        return Cost(None, "unknown")

    rate_in, rate_out, rate_read = price.input, price.output, price.cache_read or Decimal(0)
    prompt = usage.input_tokens + usage.cache_read_input_tokens + usage.cache_creation_input_tokens
    if price.long_prompt is not None and prompt > price.long_prompt.over_tokens:
        rate_in, rate_out = price.long_prompt.input, price.long_prompt.output
        rate_read = price.long_prompt.cache_read
    tokens = (
        rate_in * usage.input_tokens
        + rate_out * usage.output_tokens
        + rate_read * usage.cache_read_input_tokens
        + (price.cache_write or Decimal(0)) * usage.cache_creation_input_tokens
    ) / _MTOK
    amount = tokens + WEB_SEARCH_USD * web_searches
    return Cost(amount.quantize(_MICRO_USD), "calculated")
