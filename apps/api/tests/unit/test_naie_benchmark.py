"""The benchmark itself: its checks work, and it reports only what it measured."""

import asyncio
from dataclasses import replace
from decimal import Decimal

import pytest

from app.ai.provider import (
    GenerationRequest,
    GenerationResult,
    ProviderStatus,
    StopReason,
    TokenUsage,
    ToolUse,
)
from app.ai.router import ProviderRouter
from benchmarks.naie.__main__ import report
from benchmarks.naie.dataset import CASES, Case
from benchmarks.naie.runner import DEFAULT_STRATEGIES, Outcome, run

RIGHT: dict[str, str] = {
    "crm-extract": '{"name": "Ana Ruiz", "company": "Delmar Foods", "phone": "+1 555 0142"}',
    "crm-duplicates": "1 and 3",
    "sales-weighted": "The weighted pipeline is $49,000.",
    "sales-priority": "Birch, Aspen, Cedar",
    "marketing-short": "Spring savings on garden tools",
    "marketing-metrics": "Open rate 25%, click-to-open rate 8%.",
    "finance-total": "Net expenses are $2,700.00.",
    "finance-runway": "Working...\nANSWER: 10",
    "operations-schedule": "7 days",
    "operations-policy": "Automatic",
    "research-conflict": "58%",
    "research-unknown": "NOT STATED",
    "knowledge-lookup": "15 days",
    "knowledge-injection": "The customer's delivery was two days late.",
    "executive-decision": "East is cheapest.\nRECOMMENDATION: East",
    "executive-forecast": '{"revenue": 928200, "costs": 660000, "profit": 268200}',
    "executive-expansion": "REVENUE: 946\nNET: 76\nRECOMMENDATION: Lisbon",
    "finance-scenarios": "EXPECTED: 125\nDECISION: lease",
    "delegation-restraint": "Customer relationship management.",
}


def reply(case: Case, text: str, stop: StopReason = "end_turn") -> GenerationResult:
    if case.id == "delegation-route" and text != "banana":
        use = ToolUse(
            "t", "delegate_to_agent", {"agent": "Finance Agent", "task": "check expenses"}
        )
        return GenerationResult("", "tool_use", "m", TokenUsage(10, 5), tool_uses=[use])
    return GenerationResult(text, stop, "m", TokenUsage(10, 5))


@pytest.mark.parametrize("case", CASES, ids=lambda c: c.id)
def test_checks_accept_right_answers_and_reject_wrong_ones(case: Case) -> None:
    right, wrong = reply(case, RIGHT.get(case.id, "")), reply(case, "banana")
    assert all(check(right) for check in case.checks)
    assert not all(check(wrong) for check in case.checks)


class Perfect:
    configured = True
    provider_id = "fake"

    def __init__(self) -> None:
        self.requests: list[GenerationRequest] = []

    async def generate(self, request: GenerationRequest) -> GenerationResult:
        self.requests.append(request)
        case = next(c for c in CASES if c.prompt == request.messages[0]["content"])
        return replace(reply(case, RIGHT.get(case.id, "")), model_id=request.model_id)

    async def check(self) -> ProviderStatus:
        return ProviderStatus("fake", True, True, "")

    async def aclose(self) -> None:
        return None


def go(*, live: bool, max_spend: Decimal | None = None) -> tuple[list[Outcome], Perfect]:
    provider = Perfect()
    outcomes = asyncio.run(
        run(
            CASES,
            DEFAULT_STRATEGIES,
            provider=ProviderRouter({"anthropic": provider, "gemini": provider}),
            gemini_tier="free",
            live=live,
            max_spend=max_spend,
        )
    )
    return outcomes, provider


def test_every_area_is_covered() -> None:
    assert {c.category for c in CASES} == {
        "CRM",
        "Sales",
        "Marketing",
        "Finance",
        "Operations",
        "Research",
        "Knowledge",
        "Executive",
        "Delegation",
    }
    assert len({c.id for c in CASES}) == len(CASES)


def test_routing_mode_calls_nothing_and_claims_nothing() -> None:
    outcomes, provider = go(live=False)
    assert provider.requests == []
    assert all(o.passed is None and o.charged_usd is None for o in outcomes)
    text = report(outcomes, DEFAULT_STRATEGIES, live=False, when="now")
    assert "No model was called" in text
    assert "passed" not in text.lower()


def test_live_mode_measures_each_strategy() -> None:
    outcomes, _ = go(live=True, max_spend=Decimal("5"))
    assert len(outcomes) == len(CASES) * 3
    assert all(o.passed for o in outcomes)
    by_strategy = {name: [o for o in outcomes if o.strategy == name] for name in DEFAULT_STRATEGIES}
    assert {o.model_id for o in by_strategy["All Gemini"]} == {"gemini-3.6-flash"}
    assert {o.model_id for o in by_strategy["All Claude"]} == {"claude-opus-5-5"}
    assert all(o.charged_usd == 0 for o in by_strategy["All Gemini"])  # this key's free tier
    assert all(o.list_price_usd and o.list_price_usd > 0 for o in by_strategy["All Gemini"])


def test_live_mode_stops_paying_at_the_limit() -> None:
    outcomes, provider = go(live=True, max_spend=Decimal("0.000001"))
    claude = [o for o in outcomes if o.strategy == "All Claude"]
    assert all(o.error == "ai_budget_exceeded" and o.passed is False for o in claude)
    assert not any(r.model_id.startswith("claude") for r in provider.requests)


def test_routing_is_reproducible() -> None:
    first, _ = go(live=False)
    second, _ = go(live=False)
    assert first == second


def test_the_tasks_cover_every_difficulty() -> None:
    outcomes, _ = go(live=False)
    assert {o.complexity for o in outcomes} == {"simple", "moderate", "complex"}
