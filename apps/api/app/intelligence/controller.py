"""Execution Controller: routes and runs one agent's model turns.

    TaskRouter   one per task: the policy, recent results and circuit state
    AgentRouter  one per agent run: the chosen model, its budget holds, failover and escalation

``AgentRouter.generate`` replaces a direct ``provider.generate`` call in the runtime. It returns
the same result, and the runtime still applies tool policy, approvals and limits to it.

Adaptive agents may change model. Fixed agents always use their own model: they are still
checked against the policy and budget, and their calls are recorded.
"""

import asyncio
import json
import random
import time
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from app.ai.catalog import ALL_EFFORTS, Effort
from app.ai.provider import (
    NO_PROVIDER_MESSAGE,
    GenerationRequest,
    GenerationResult,
    Message,
    ModelProvider,
    ProviderNotConfiguredError,
)
from app.ai.router import connected_providers
from app.core.errors import AppError
from app.core.logging import get_logger
from app.intelligence.analyzer import AnalysisInput, analyze, estimate_tokens
from app.intelligence.evaluation import Evaluation, evaluate, is_final
from app.intelligence.failover import (
    CREDENTIAL_OPEN_SECONDS,
    MISSING_MODEL_OPEN_SECONDS,
    OPEN_SECONDS,
    CircuitBreaker,
    FailureKind,
    classify_failure,
    may_have_been_billed,
    retry_after_seconds,
)
from app.intelligence.portable import make_portable, message_chars
from app.intelligence.registry import (
    REGISTRY,
    BillingTier,
    Cost,
    ModelCapability,
    billing_tier,
    token_cost,
)
from app.intelligence.routing import (
    REASON_TEXT,
    BudgetExceededError,
    BudgetState,
    ModelStats,
    NoEligibleModelError,
    RoutingContext,
    decide,
    maximum_cost,
    raise_if_unroutable,
)
from app.intelligence.store import AttemptRecord, BudgetRefusedError, RoutingStore
from app.intelligence.types import RoutingDecision, RoutingPolicy, TaskAnalysis, Trigger
from app.services.plans import PlanLimitError

logger = get_logger("nexus.intelligence")

MAX_FAILOVERS_PER_TURN = 2
MAX_REROUTES_PER_TURN = 3
# With nothing else to switch to, a rate-limited call waits this long at most.
MAX_RATE_LIMIT_WAIT_SECONDS = 10
BACKOFF_BASE_SECONDS = 0.5
# A model that sends invalid tool input this many turns in a row is replaced.
MAX_INVALID_TOOL_TURNS = 2

Emit = Callable[[str, str, dict[str, Any]], Awaitable[None]]


@dataclass(frozen=True, slots=True)
class RoutedAgent:
    name: str
    agent_type: str
    model_id: str
    effort: str
    temperature: float | None
    tools: tuple[str, ...]
    max_output_tokens: int
    max_steps: int
    adaptive: bool
    max_tool_level: int = 0
    can_delegate: bool = False


def backoff_seconds(attempt: int) -> float:
    """Exponential with jitter: about 0.5 s, then 1 s."""
    base: float = BACKOFF_BASE_SECONDS * 2**attempt
    return base + random.uniform(0, base / 2)  # noqa: S311 - jitter, not security


def fit_effort(wanted: str, model: ModelCapability) -> Effort:
    """The agent's effort, lowered if this model doesn't offer it."""
    allowed = model.spec.efforts
    order = list(ALL_EFFORTS)
    at_most = order[: order.index(wanted) + 1] if wanted in order else order
    return next((e for e in reversed(at_most) if e in allowed), model.spec.default_effort)


class TaskRouter:
    def __init__(
        self,
        *,
        provider: ModelProvider,
        store: RoutingStore,
        breaker: CircuitBreaker,
        policy: RoutingPolicy,
        stats: dict[str, ModelStats],
        gemini_tier: BillingTier = "free",
    ) -> None:
        self.provider = provider
        self.store = store
        self.breaker = breaker
        self.policy = policy
        self.stats = stats
        self.gemini_tier: BillingTier = gemini_tier

    @classmethod
    async def create(
        cls,
        *,
        provider: ModelProvider,
        store: RoutingStore,
        breaker: CircuitBreaker,
        gemini_tier: BillingTier = "free",
    ) -> "TaskRouter":
        policy, stats = await store.load()
        return cls(
            provider=provider,
            store=store,
            breaker=breaker,
            policy=policy,
            stats=stats,
            gemini_tier=gemini_tier,
        )

    async def start(
        self,
        agent: RoutedAgent,
        *,
        text: str,
        system: str,
        messages: list[Message],
        tools: list[dict[str, Any]],
        run_id: uuid.UUID | None,
        emit: Emit,
    ) -> "AgentRouter":
        """Analyze the task and choose the agent's first model."""
        if not self.provider.configured:
            raise ProviderNotConfiguredError(NO_PROVIDER_MESSAGE)
        context = len(system) + message_chars(messages) + len(json.dumps(tools, default=str))
        analysis = analyze(
            AnalysisInput(
                text=text,
                agent_type=agent.agent_type,
                tools=agent.tools,
                max_tool_level=agent.max_tool_level,
                can_delegate=agent.can_delegate,
                context_chars=max(0, context - len(text)),
                # The last message is the task itself.
                history=json.dumps(messages[:-1], default=str),
                max_output_tokens=agent.max_output_tokens,
                max_steps=agent.max_steps,
            ),
            self.policy.scoring.thresholds,
        )
        router = AgentRouter(self, agent, analysis, run_id=run_id, emit=emit)
        await router.choose_first()
        return router


class AgentRouter:
    def __init__(
        self,
        task: TaskRouter,
        agent: RoutedAgent,
        analysis: TaskAnalysis,
        *,
        run_id: uuid.UUID | None,
        emit: Emit,
    ) -> None:
        self._task = task
        self._agent = agent
        self._analysis = analysis
        self._run_id = run_id
        self._emit = emit
        self._policy = task.policy
        self.adaptive = agent.adaptive and task.policy.routing_mode == "adaptive"
        self.model_id = agent.model_id
        self._decision_id: uuid.UUID | None = None
        self._attempts = 0  # under the current decision
        self._escalations = 0
        self._tried: set[str] = set()
        self._switch_reason: str | None = None  # recorded on the attempts that follow a switch
        self._announce: str | None = None  # "failover" or "escalation" in progress
        self._evaluation: Evaluation | None = None
        self._used_web = False
        self._invalid_tool_turns = 0

    # --- Choosing ------------------------------------------------------------------

    async def _note(self, type_: str, message: str, **data: Any) -> None:
        """Timeline event, for adaptive agents. A fixed agent's timeline stays as it was."""
        if self.adaptive:
            await self._emit(type_, message, data)

    @property
    def _model(self) -> ModelCapability:
        return REGISTRY[self.model_id]

    def _tier(self, provider: str) -> BillingTier:
        return billing_tier(provider, self._task.gemini_tier)

    async def _decide(
        self,
        trigger: Trigger,
        analysis: TaskAnalysis,
        *,
        tried: frozenset[str] = frozenset(),
        stronger_than: int | None = None,
    ) -> tuple[RoutingDecision, uuid.UUID]:
        task = self._task
        connected = frozenset(connected_providers(task.provider))
        unavailable: frozenset[str] = frozenset()
        if self.adaptive:
            unavailable = await task.breaker.unavailable(
                [*REGISTRY, *{m.provider for m in REGISTRY.values()}]
            )
        else:
            # ProviderRouter names the missing setting better than a routing error would.
            connected = frozenset(m.provider for m in REGISTRY.values())
        decision = decide(
            analysis,
            RoutingContext(
                policy=self._policy,
                connected=connected,
                gemini_tier=task.gemini_tier,
                unavailable=unavailable,
                budget=await task.store.budget() if self._policy.has_budget else BudgetState(),
                stats=task.stats,
            ),
            max_output_tokens=self._agent.max_output_tokens,
            preferred_model_id=self._agent.model_id,
            fixed_model_id=None if self.adaptive else self._agent.model_id,
            tried=tried,
            stronger_than=stronger_than,
        )
        decision_id = await task.store.record_decision(
            decision,
            analysis,
            policy=self._policy,
            mode="adaptive" if self.adaptive else "fixed",
            trigger=trigger,
            run_id=self._run_id,
            agent_name=self._agent.name,
            escalation_number=self._escalations + (1 if trigger == "escalation" else 0),
        )
        logger.info(
            "naie.decision",
            trigger=trigger,
            selected=decision.selected_model_id,
            complexity=analysis.complexity_score,
            decision_id=str(decision_id),
        )
        return decision, decision_id

    async def choose_first(self) -> None:
        analysis = self._analysis
        await self._note("model.routing.started", f"Choosing a model for {self._agent.name}")
        await self._note(
            "model.routing.analyzed",
            f"{analysis.complexity_class.capitalize()} task "
            f"(complexity {analysis.complexity_score:.0f} of 100)",
            complexity_score=analysis.complexity_score,
            complexity_class=analysis.complexity_class,
            category=analysis.category,
            privacy_class=analysis.privacy_class,
        )
        decision, decision_id = await self._decide("initial", analysis)
        if decision.selected_model_id is None:
            await self._rejected(decision, decision_id)
        raise_if_unroutable(decision)
        self._use(decision, decision_id)
        await self._selected(decision, decision_id)

    async def _selected(self, decision: RoutingDecision, decision_id: uuid.UUID) -> None:
        selected = decision.selected
        await self._note(
            "model.routing.selected",
            decision.reason,
            model=decision.selected_model_id,
            provider=decision.selected_provider,
            decision_id=str(decision_id),
            estimated_cost_usd=str(selected.estimated_cost_usd) if selected else None,
        )

    async def _rejected(self, decision: RoutingDecision, decision_id: uuid.UUID) -> None:
        type_ = "model.budget.exceeded" if decision.blocked_by_budget else "model.routing.rejected"
        await self._emit(type_, decision.reason, {"decision_id": str(decision_id)})

    def _use(self, decision: RoutingDecision, decision_id: uuid.UUID) -> None:
        assert decision.selected_model_id is not None  # noqa: S101 - callers check
        self.model_id = decision.selected_model_id
        self._decision_id = decision_id
        self._attempts = 0

    def _switch(
        self, decision: RoutingDecision, decision_id: uuid.UUID, messages: list[Message]
    ) -> None:
        old = self._model.provider
        before = self.model_id
        self._use(decision, decision_id)
        self._invalid_tool_turns = 0
        if self.model_id != before:
            make_portable(messages, old_provider=old, new_provider=self._model.provider)

    # --- Running -------------------------------------------------------------------

    async def generate(
        self, *, system: str, messages: list[Message], tools: list[dict[str, Any]]
    ) -> GenerationResult:
        """One model turn, with budget holds and failover. ``messages`` may be rewritten."""
        failovers = 0
        while True:
            chars = len(system) + message_chars(messages) + len(json.dumps(tools, default=str))
            turn = self._analysis.model_copy(
                update={"estimated_input_tokens": estimate_tokens(chars)}
            )
            reservation = await self._reserve(turn, messages)
            try:
                return await self._attempt(reservation, system, messages, tools)
            except AppError as exc:
                if not await self._fail_over(exc, turn, messages, failovers):
                    raise
                failovers += 1

    async def _reserve(
        self, turn: TaskAnalysis, messages: list[Message]
    ) -> tuple[uuid.UUID, Decimal | None]:
        for _ in range(MAX_REROUTES_PER_TURN):
            model = self._model
            if turn.estimated_input_tokens + self._output_limit(model) > model.spec.context_window:
                await self._reroute(turn, messages)  # the conversation outgrew this model
                continue
            amount = maximum_cost(
                model, turn, self._output_limit(model), self._tier(model.provider)
            )
            assert self._decision_id is not None  # noqa: S101 - set by choose_first
            try:
                reservation = await self._task.store.reserve(
                    self._policy,
                    decision_id=self._decision_id,
                    provider=model.provider,
                    model_id=model.id,
                    amount=amount,
                )
            except BudgetRefusedError as exc:
                reasons = "; ".join(REASON_TEXT[r] for r in exc.reasons)
                await self._emit(
                    "model.budget.exceeded",
                    f"{model.spec.display_name} can't be used now: {reasons}.",
                    {"model": model.id, "reasons": [r.value for r in exc.reasons]},
                )
                if not self.adaptive:
                    raise BudgetExceededError(
                        f"The AI budget doesn't allow this call: {reasons}."
                    ) from exc
                await self._reroute(turn, messages)
                continue
            if self._policy.has_budget:
                await self._emit(
                    "model.budget.reserved",
                    f"Held up to ${amount} for {model.spec.display_name}",
                    {"model": model.id, "reserved_usd": str(amount)},
                )
            return reservation, amount
        raise NoEligibleModelError("No model fits this task's size and budget.")

    async def _reroute(self, turn: TaskAnalysis, messages: list[Message]) -> None:
        decision, decision_id = await self._decide("reroute", turn)
        if decision.selected_model_id is None:
            await self._rejected(decision, decision_id)
        raise_if_unroutable(decision)
        self._switch(decision, decision_id, messages)
        self._switch_reason = "reroute"
        await self._selected(decision, decision_id)

    def _output_limit(self, model: ModelCapability) -> int:
        return min(self._agent.max_output_tokens, model.spec.max_output_tokens)

    async def _attempt(
        self,
        reservation: tuple[uuid.UUID, Decimal | None],
        system: str,
        messages: list[Message],
        tools: list[dict[str, Any]],
    ) -> GenerationResult:
        model = self._model
        self._attempts += 1
        started_at, clock = datetime.now(UTC), time.perf_counter()
        await self._note(
            "model.execution.started",
            f"{model.spec.display_name} is working",
            model=model.id,
            attempt=self._attempts,
        )

        async def failed(status: str, code: str, *, billed: bool) -> None:
            await self._task.store.settle(reservation[0], actual=None, released=not billed)
            await self._record(
                model.id,
                status,
                started_at,
                clock,
                cost=Cost(None, "unknown"),
                failure_code=code,
            )

        try:
            result = await self._task.provider.generate(
                GenerationRequest(
                    model_id=model.id,
                    system=system,
                    messages=messages,
                    max_output_tokens=self._output_limit(model),
                    effort=fit_effort(self._agent.effort, model),
                    temperature=self._agent.temperature,
                    tools=tools,
                )
            )
        except asyncio.CancelledError:
            # Timed out or shutting down. The provider may still bill, so keep the hold.
            await asyncio.shield(failed("cancelled", "cancelled", billed=True))
            raise
        except Exception as exc:
            code = exc.code if isinstance(exc, AppError) else "internal_error"
            await failed("failed", code, billed=may_have_been_billed(exc))
            await self._note(
                "model.execution.failed",
                f"{model.spec.display_name} didn't answer",
                model=model.id,
                code=code,
            )
            raise
        await self._succeeded(model, result, reservation, started_at, clock)
        return result

    async def _succeeded(
        self,
        model: ModelCapability,
        result: GenerationResult,
        reservation: tuple[uuid.UUID, Decimal | None],
        started_at: datetime,
        clock: float,
    ) -> None:
        cost = self._cost(model, result)
        await self._task.store.settle(reservation[0], actual=cost.amount_usd)
        await self._task.breaker.success(model.id)
        self._used_web = self._used_web or bool(result.server_tool_uses)
        self._evaluation = (
            evaluate(result, self._analysis, used_web=self._used_web) if is_final(result) else None
        )
        evaluation = self._evaluation
        reported = result.usage.total > 0
        await self._record(
            # A provider may answer with its own fallback model; record what really answered.
            result.model_id if result.fallback_used else model.id,
            "succeeded",
            started_at,
            clock,
            cost=cost,
            input_tokens=result.usage.input_tokens if reported else None,
            output_tokens=result.usage.output_tokens if reported else None,
            evaluation=evaluation,
        )
        await self._note(
            "model.execution.completed",
            f"{model.spec.display_name} answered",
            model=model.id,
            cost_usd=str(cost.amount_usd) if cost.amount_usd is not None else None,
            cost_status=cost.status,
        )
        if self._policy.has_budget:
            spent = f"${cost.amount_usd}" if cost.amount_usd is not None else "an unknown amount"
            await self._emit(
                "model.budget.reconciled",
                f"{model.spec.display_name} used {spent} of ${reservation[1]} held",
                {
                    "model": model.id,
                    "actual_usd": str(cost.amount_usd) if cost.amount_usd is not None else None,
                    "cost_status": cost.status,
                },
            )
        if self._announce == "failover":
            self._announce = None
            await self._note(
                "model.failover.completed",
                f"{model.spec.display_name} took over",
                model=model.id,
            )
        if evaluation is not None:
            await self._note(
                "model.evaluation.completed",
                "The answer passed its checks"
                if evaluation.passed
                else f"The answer has a problem: {(evaluation.reason or '').replace('_', ' ')}",
                score=evaluation.score,
                reason=evaluation.reason,
            )
            if self._announce == "escalation":
                self._announce = None
                await self._note(
                    "model.escalation.completed",
                    f"{model.spec.display_name} finished the second attempt",
                    model=model.id,
                    score=evaluation.score,
                )

    def _cost(self, model: ModelCapability, result: GenerationResult) -> Cost:
        if result.usage.total == 0:
            return Cost(None, "unknown")
        # With a provider-side fallback, only the answering model's price applies.
        priced = REGISTRY.get(result.model_id) if result.fallback_used else model
        if priced is None:
            return Cost(None, "unknown")
        searches = sum(1 for use in result.server_tool_uses if use.name == "web_search")
        return token_cost(
            priced, result.usage, tier=self._tier(priced.provider), web_searches=searches
        )

    async def _record(
        self,
        model_id: str,
        status: str,
        started_at: datetime,
        clock: float,
        *,
        cost: Cost,
        input_tokens: int | None = None,
        output_tokens: int | None = None,
        failure_code: str | None = None,
        evaluation: Evaluation | None = None,
    ) -> None:
        assert self._decision_id is not None  # noqa: S101 - set by choose_first
        await self._task.store.record_attempt(
            self._decision_id,
            AttemptRecord(
                model_id=model_id,
                provider=self._model.provider,
                number=self._attempts,
                status=status,
                started_at=started_at,
                latency_ms=round((time.perf_counter() - clock) * 1000),
                cost=cost,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                failure_code=failure_code,
                evaluation_score=evaluation.score if evaluation else None,
                evaluation_reason=evaluation.reason if evaluation else None,
                escalation_reason=self._switch_reason,
            ),
        )

    # --- Failover ------------------------------------------------------------------

    async def _fail_over(
        self, exc: AppError, turn: TaskAnalysis, messages: list[Message], failovers: int
    ) -> bool:
        """Move to another model after a provider failure. False means give up."""
        kind = classify_failure(exc)
        model, breaker = self._model, self._task.breaker
        wait = retry_after_seconds(exc)
        if kind is FailureKind.TRANSIENT:
            await breaker.failure(model.id)
        elif kind is FailureKind.RATE_LIMITED:
            await breaker.open(model.id, wait or OPEN_SECONDS)
        elif kind is FailureKind.MODEL_UNAVAILABLE:
            await breaker.open(model.id, MISSING_MODEL_OPEN_SECONDS)
        elif kind is FailureKind.CREDENTIALS:
            # Not retried: a rejected key needs a person. Later tasks avoid the provider.
            await breaker.open(model.provider, CREDENTIAL_OPEN_SECONDS)

        if (
            not self.adaptive
            or not self._policy.failover_enabled
            or failovers >= MAX_FAILOVERS_PER_TURN
            or kind in (FailureKind.CREDENTIALS, FailureKind.OTHER)
        ):
            return False

        await self._note(
            "model.failover.started",
            f"{model.spec.display_name} is unavailable; looking for another model",
            model=model.id,
            code=exc.code,
        )
        self._tried.add(model.id)
        decision, decision_id = await self._decide("failover", turn, tried=frozenset(self._tried))
        if decision.selected_model_id is None:
            await self._rejected(decision, decision_id)
            if kind is FailureKind.RATE_LIMITED and 0 < wait <= MAX_RATE_LIMIT_WAIT_SECONDS:
                self._tried.discard(model.id)
                await asyncio.sleep(wait + random.uniform(0, 1))  # noqa: S311 - jitter
                return True
            return False
        await asyncio.sleep(backoff_seconds(failovers))
        self._switch(decision, decision_id, messages)
        self._switch_reason = f"failover:{exc.code}"[:60]
        self._announce = "failover"
        await self._selected(decision, decision_id)
        return True

    # --- Escalation ----------------------------------------------------------------

    @property
    def score(self) -> int:
        """Evaluation of the latest final answer."""
        return self._evaluation.score if self._evaluation else 0

    async def wants_another_try(self, messages: list[Message]) -> bool:
        """After a final answer: True if a stronger model should answer instead."""
        evaluation = self._evaluation
        if evaluation is None or evaluation.passed or not evaluation.retryable:
            return False
        return await self._escalate(evaluation.reason or "failed_check", messages)

    async def tools_finished(self, messages: list[Message], *, all_invalid: bool) -> None:
        """After a turn's tool calls: replace a model that keeps sending invalid input."""
        self._invalid_tool_turns = self._invalid_tool_turns + 1 if all_invalid else 0
        if self._invalid_tool_turns >= MAX_INVALID_TOOL_TURNS:
            self._invalid_tool_turns = 0
            await self._escalate("repeated_invalid_tool_input", messages)

    async def _escalate(self, reason: str, messages: list[Message]) -> bool:
        if (
            not self.adaptive
            or not self._policy.escalation_enabled
            or self._escalations >= self._policy.max_escalations
        ):
            return False
        try:
            await self._task.store.require_tokens()
        except PlanLimitError:
            return False
        self._tried.add(self.model_id)
        turn = self._analysis.model_copy(
            update={
                "estimated_input_tokens": max(
                    self._analysis.estimated_input_tokens, estimate_tokens(message_chars(messages))
                )
            }
        )
        decision, decision_id = await self._decide(
            "escalation",
            turn,
            tried=frozenset(self._tried),
            stronger_than=self._model.quality,
        )
        if decision.selected_model_id is None:
            await self._rejected(decision, decision_id)
            return False
        self._escalations += 1
        previous = self._model.spec.display_name
        self._switch(decision, decision_id, messages)
        self._switch_reason = f"escalation:{reason}"[:60]
        self._announce = "escalation"
        await self._note(
            "model.escalation.started",
            f"{previous}'s answer had a problem ({reason.replace('_', ' ')}); "
            f"trying {self._model.spec.display_name}",
            model=self.model_id,
            reason=reason,
            escalation=self._escalations,
        )
        return True
