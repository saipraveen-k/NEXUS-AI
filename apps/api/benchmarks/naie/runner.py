"""Runs the benchmark through the real routing code, with records kept in memory.

``routing`` mode makes no model calls: it reports what would be chosen and its *estimated* cost.
``live`` mode calls real models and reports what was *measured*.
"""

import asyncio
import time
import uuid
from contextlib import AbstractAsyncContextManager
from dataclasses import asdict, dataclass
from decimal import Decimal
from typing import Any

from app.ai.prompts import build_system_prompt
from app.ai.provider import ModelProvider, TokenUsage, user_text
from app.core.errors import AppError
from app.intelligence.controller import RoutedAgent, TaskRouter
from app.intelligence.failover import MemoryCircuitBreaker
from app.intelligence.registry import REGISTRY, BillingTier, token_cost
from app.intelligence.routing import BudgetState, ModelStats, budget_rejections
from app.intelligence.store import AttemptRecord, BudgetRefusedError, RoutingStore
from app.intelligence.types import RoutingDecision, RoutingPolicy, TaskAnalysis

from .dataset import Case

MAX_OUTPUT_TOKENS = 4096

# What each strategy does: None routes adaptively, a model id pins that model.
DEFAULT_STRATEGIES: dict[str, str | None] = {
    "All Gemini": "gemini-3.6-flash",
    "All Claude": "claude-opus-5-5",
    "NAIE Adaptive": None,
}


def _no_database() -> AbstractAsyncContextManager[Any]:
    raise RuntimeError("The benchmark doesn't use the database.")


class MemoryStore(RoutingStore):
    """Keeps the records of one answer. Spending is shared across the whole benchmark."""

    def __init__(self, spending: dict[uuid.UUID, Decimal]) -> None:
        super().__init__(_no_database, organization_id=uuid.uuid4(), task_id=None)
        self._spending = spending
        self.decisions: list[RoutingDecision] = []
        self.analyses: list[TaskAnalysis] = []
        self.attempts: list[AttemptRecord] = []

    async def load(self) -> tuple[RoutingPolicy, dict[str, ModelStats]]:
        return RoutingPolicy(), {}

    async def budget(self) -> BudgetState:
        return BudgetState(month=sum(self._spending.values(), Decimal(0)))

    async def require_tokens(self) -> None:
        return None

    async def record_decision(
        self, decision: RoutingDecision, analysis: TaskAnalysis, **_: Any
    ) -> uuid.UUID:
        self.decisions.append(decision)
        self.analyses.append(analysis)
        return uuid.uuid4()

    async def reserve(
        self, policy: RoutingPolicy, *, provider: str, amount: Decimal | None, **_: Any
    ) -> uuid.UUID:
        refused = budget_rejections(policy, await self.budget(), provider, amount)
        if refused:
            raise BudgetRefusedError(refused)
        key = uuid.uuid4()
        self._spending[key] = amount or Decimal(0)
        return key

    async def settle(
        self, reservation_id: uuid.UUID, *, actual: Decimal | None, released: bool = False
    ) -> None:
        if released:
            self._spending[reservation_id] = Decimal(0)
        elif actual is not None:
            self._spending[reservation_id] = actual

    async def record_attempt(self, decision_id: uuid.UUID, attempt: AttemptRecord) -> None:
        self.attempts.append(attempt)


@dataclass(frozen=True, slots=True)
class Outcome:
    strategy: str
    case: str
    category: str
    complexity: str
    model_id: str | None  # the model that answered, or was chosen
    estimated_cost_usd: Decimal | None  # before the call, at list price
    # The rest are None unless a model was called.
    passed: bool | None = None
    error: str | None = None
    calls: int | None = None
    seconds: float | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    list_price_usd: Decimal | None = None  # for reported tokens, ignoring free tiers
    charged_usd: Decimal | None = None  # what this key's tier is charged; None = unknown

    def as_dict(self) -> dict[str, Any]:
        return {k: str(v) if isinstance(v, Decimal) else v for k, v in asdict(self).items()}


def _list_price(attempts: list[AttemptRecord]) -> Decimal | None:
    total = Decimal(0)
    for a in attempts:
        if a.status != "succeeded":
            continue
        model = REGISTRY.get(a.model_id)
        if model is None or a.input_tokens is None:
            return None
        cost = token_cost(model, TokenUsage(a.input_tokens, a.output_tokens or 0), tier="paid")
        if cost.amount_usd is None:
            return None
        total += cost.amount_usd
    return total


async def run_case(
    case: Case,
    strategy: str,
    model_id: str | None,
    *,
    provider: ModelProvider,
    policy: RoutingPolicy,
    gemini_tier: BillingTier,
    breaker: MemoryCircuitBreaker,
    spending: dict[uuid.UUID, Decimal],
    live: bool,
) -> Outcome:
    store = MemoryStore(spending)
    router = TaskRouter(
        provider=provider,
        store=store,
        breaker=breaker,
        policy=policy,
        stats={},
        gemini_tier=gemini_tier,
    )
    system = build_system_prompt(
        organization_name="Benchmark Co",
        agent_name=f"{case.category} Agent",
        instructions="Answer the task exactly as asked.",
    )
    messages = [user_text(case.prompt)]
    tools = list(case.tools)

    async def quiet(type_: str, message: str, data: dict[str, Any]) -> None:
        return None

    error: str | None = None
    result = None
    started = time.perf_counter()
    try:
        agent = await router.start(
            RoutedAgent(
                name=f"{case.category} Agent",
                agent_type=case.agent_type,
                model_id=model_id or "claude-opus-5-5",
                effort="medium",
                temperature=None,
                tools=tuple(t["name"] for t in tools),
                max_output_tokens=MAX_OUTPUT_TOKENS,
                max_steps=1,
                adaptive=model_id is None,
                can_delegate=case.agent_type == "supervisor",
            ),
            text=case.prompt,
            system=system,
            messages=messages,
            tools=tools,
            run_id=None,
            emit=quiet,
        )
        if live:
            result = await agent.generate(system=system, messages=messages, tools=tools)
            while await agent.wants_another_try(messages):
                result = await agent.generate(system=system, messages=messages, tools=tools)
    except AppError as exc:
        error = exc.code
    seconds = time.perf_counter() - started

    first = store.decisions[0].selected if store.decisions else None
    analysis = store.analyses[0] if store.analyses else None
    estimate = None
    if first is not None and analysis is not None:
        estimate = token_cost(
            REGISTRY[first.model_id],
            TokenUsage(analysis.estimated_input_tokens, analysis.estimated_output_tokens),
            tier="paid",
        ).amount_usd
    answered = [a for a in store.attempts if a.status == "succeeded"]
    outcome: dict[str, Any] = {
        "strategy": strategy,
        "case": case.id,
        "category": case.category,
        "complexity": analysis.complexity_class if analysis else "unknown",
        "model_id": answered[-1].model_id if answered else (first.model_id if first else None),
        "estimated_cost_usd": estimate,
        "error": error,
    }
    if not live:
        return Outcome(**outcome)
    known = [a.cost.amount_usd for a in store.attempts if a.cost.amount_usd is not None]
    return Outcome(
        **outcome,
        passed=result is not None and all(check(result) for check in case.checks),
        calls=len(store.attempts),
        seconds=round(seconds, 2),
        input_tokens=sum(a.input_tokens or 0 for a in answered),
        output_tokens=sum(a.output_tokens or 0 for a in answered),
        list_price_usd=_list_price(store.attempts),
        charged_usd=sum(known, Decimal(0)) if len(known) == len(store.attempts) else None,
    )


async def run(
    cases: tuple[Case, ...],
    strategies: dict[str, str | None],
    *,
    provider: ModelProvider,
    gemini_tier: BillingTier,
    live: bool,
    max_spend: Decimal | None = None,
    delay: float = 0,
) -> list[Outcome]:
    outcomes: list[Outcome] = []
    spending: dict[uuid.UUID, Decimal] = {}
    # The tasks are invented, so every model may see them; otherwise strategies couldn't compare.
    policy = RoutingPolicy(monthly_budget_usd=max_spend, privacy_policy="standard")
    for case in cases:
        for strategy, model_id in strategies.items():
            outcomes.append(
                await run_case(
                    case,
                    strategy,
                    model_id,
                    provider=provider,
                    policy=policy,
                    gemini_tier=gemini_tier,
                    # A fresh breaker each time, so one strategy's failures don't steer another.
                    breaker=MemoryCircuitBreaker(),
                    spending=spending,
                    live=live,
                )
            )
            if live and delay:
                await asyncio.sleep(delay)
    return outcomes
