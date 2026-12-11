"""Real model calls. They cost money, so they run only when asked for:

    RUN_LIVE_AI_TESTS=1 uv run pytest tests/live

Needs the provider keys in .env. Spends at most MAX_SPEND.
"""

import asyncio
import os
from decimal import Decimal

import pytest

from app.ai.router import build_model_provider, connected_providers
from app.core.config import Settings
from benchmarks.naie.dataset import CASES
from benchmarks.naie.runner import Outcome, run

pytestmark = pytest.mark.skipif(
    os.environ.get("RUN_LIVE_AI_TESTS") != "1", reason="Set RUN_LIVE_AI_TESTS=1 to call models."
)

MAX_SPEND = Decimal("0.05")
CASE = next(c for c in CASES if c.id == "sales-weighted")


@pytest.mark.parametrize(
    ("needs", "model_id"),
    [("anthropic", "claude-haiku-5-5"), ("gemini", "gemini-3.5-flash-lite"), (None, None)],
    ids=["claude", "gemini", "adaptive"],
)
def test_a_real_model_answers(needs: str | None, model_id: str | None) -> None:
    settings = Settings()

    async def go() -> Outcome:
        provider = build_model_provider(settings)
        try:
            connected = connected_providers(provider)
            if not connected or (needs is not None and needs not in connected):
                pytest.skip(f"No key is set for {needs or 'any provider'}.")
            [outcome] = await run(
                (CASE,),
                {"live": model_id},
                provider=provider,
                gemini_tier=settings.gemini_billing_tier,
                live=True,
                max_spend=MAX_SPEND,
            )
            return outcome
        finally:
            await provider.aclose()

    outcome = asyncio.run(go())
    assert outcome.error is None, outcome
    assert outcome.passed, outcome
    assert outcome.input_tokens
