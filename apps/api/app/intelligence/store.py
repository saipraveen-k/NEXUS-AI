"""Reads and writes for routing: policy, history, observed results and the budget ledger.

Every statement runs in a tenant session acting as the task's creator (or the admin testing an
agent), so row-level security applies as it does everywhere else.
"""

import uuid
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import case, func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.intelligence.registry import Cost
from app.intelligence.routing import BudgetState, ModelStats, budget_rejections
from app.intelligence.types import (
    Rejection,
    RoutingDecision,
    RoutingMode,
    RoutingPolicy,
    ScoringConfig,
    TaskAnalysis,
    Trigger,
)
from app.models.intelligence import (
    ModelBudgetReservation,
    ModelExecutionAttempt,
    ModelRoutingDecision,
    ModelRoutingPolicy,
)
from app.services.plans import month_bounds, require_tokens

STATS_WINDOW_DAYS = 7

SessionFactory = Callable[[], AbstractAsyncContextManager[AsyncSession]]


class BudgetRefusedError(Exception):
    def __init__(self, reasons: list[Rejection]) -> None:
        super().__init__(", ".join(reasons))
        self.reasons = reasons


def to_policy(row: ModelRoutingPolicy) -> RoutingPolicy:
    return RoutingPolicy(
        id=row.id,
        name=row.name,
        version=row.version,
        routing_mode=row.routing_mode,
        optimization=row.optimization,
        enabled_providers=row.enabled_providers,
        allowed_models=row.allowed_models,
        excluded_models=row.excluded_models,
        monthly_budget_usd=row.monthly_budget_usd,
        max_task_cost_usd=row.max_task_cost_usd,
        max_attempt_cost_usd=row.max_attempt_cost_usd,
        provider_budgets_usd={k: Decimal(v) for k, v in row.provider_budgets_usd.items()},
        escalation_enabled=row.escalation_enabled,
        max_escalations=row.max_escalations,
        failover_enabled=row.failover_enabled,
        min_quality_score=row.min_quality_score,
        privacy_policy=row.privacy_policy,
        scoring=ScoringConfig.model_validate(row.scoring),
    )


async def active_policy(session: AsyncSession, organization_id: uuid.UUID) -> RoutingPolicy:
    row = await session.scalar(
        select(ModelRoutingPolicy).where(
            ModelRoutingPolicy.organization_id == organization_id, ModelRoutingPolicy.is_active
        )
    )
    return to_policy(row) if row else RoutingPolicy()


# What a reservation counts for: nothing once released, the real cost once known, and
# otherwise the amount held. A crashed worker's hold therefore stays counted.
_COUNTED = case(
    (ModelBudgetReservation.status == "released", Decimal(0)),
    else_=func.coalesce(
        ModelBudgetReservation.actual_usd, ModelBudgetReservation.reserved_usd, Decimal(0)
    ),
)


async def budget_state(
    session: AsyncSession,
    organization_id: uuid.UUID,
    task_id: uuid.UUID | None = None,
    now: datetime | None = None,
) -> BudgetState:
    start, _ = month_bounds(now or datetime.now(UTC))
    rows = (
        await session.execute(
            select(ModelBudgetReservation.provider, func.sum(_COUNTED))
            .where(
                ModelBudgetReservation.organization_id == organization_id,
                ModelBudgetReservation.created_at >= start,
            )
            .group_by(ModelBudgetReservation.provider)
        )
    ).all()
    by_provider = {provider: Decimal(total) for provider, total in rows}
    task_total = Decimal(0)
    if task_id is not None:
        task_total = Decimal(
            await session.scalar(
                select(func.coalesce(func.sum(_COUNTED), 0)).where(
                    ModelBudgetReservation.task_id == task_id
                )
            )
            or 0
        )
    return BudgetState(
        month=sum(by_provider.values(), Decimal(0)), task=task_total, by_provider=by_provider
    )


async def model_stats(session: AsyncSession, organization_id: uuid.UUID) -> dict[str, ModelStats]:
    """How each model has done for this organization lately."""
    succeeded = ModelExecutionAttempt.status == "succeeded"
    rows = (
        await session.execute(
            select(
                ModelExecutionAttempt.model_id,
                func.count(),
                func.count().filter(succeeded),
                func.avg(ModelExecutionAttempt.latency_ms).filter(succeeded),
            )
            .where(
                ModelExecutionAttempt.organization_id == organization_id,
                ModelExecutionAttempt.status != "cancelled",
                ModelExecutionAttempt.started_at
                >= datetime.now(UTC) - timedelta(days=STATS_WINDOW_DAYS),
            )
            .group_by(ModelExecutionAttempt.model_id)
        )
    ).all()
    return {
        model_id: ModelStats(count, ok, float(latency) if latency is not None else None)
        for model_id, count, ok, latency in rows
    }


@dataclass(frozen=True, slots=True)
class AttemptRecord:
    model_id: str
    provider: str
    number: int
    status: str
    started_at: datetime
    latency_ms: int
    cost: Cost
    input_tokens: int | None = None
    output_tokens: int | None = None
    failure_code: str | None = None
    evaluation_score: int | None = None
    evaluation_reason: str | None = None
    escalation_reason: str | None = None


class RoutingStore:
    """One task's routing records. ``task_id`` is None for an agent test run."""

    def __init__(
        self, session: SessionFactory, *, organization_id: uuid.UUID, task_id: uuid.UUID | None
    ) -> None:
        self._session = session
        self.organization_id = organization_id
        self.task_id = task_id

    async def load(self) -> tuple[RoutingPolicy, dict[str, ModelStats]]:
        async with self._session() as session:
            return (
                await active_policy(session, self.organization_id),
                await model_stats(session, self.organization_id),
            )

    async def budget(self) -> BudgetState:
        async with self._session() as session:
            return await budget_state(session, self.organization_id, self.task_id)

    async def require_tokens(self) -> None:
        async with self._session() as session:
            await require_tokens(session, self.organization_id)

    async def record_decision(
        self,
        decision: RoutingDecision,
        analysis: TaskAnalysis,
        *,
        policy: RoutingPolicy,
        mode: RoutingMode,
        trigger: Trigger,
        run_id: uuid.UUID | None,
        agent_name: str,
        escalation_number: int,
    ) -> uuid.UUID:
        selected = decision.selected
        candidates: list[dict[str, Any]] = [c.model_dump(mode="json") for c in decision.candidates]
        row = ModelRoutingDecision(
            id=uuid.uuid4(),
            organization_id=self.organization_id,
            task_id=self.task_id,
            agent_run_id=run_id,
            agent_name=agent_name[:80],
            policy_id=policy.id,
            policy_version=policy.version,
            routing_mode=mode,
            trigger=trigger,
            complexity_score=Decimal(str(analysis.complexity_score)),
            complexity_class=analysis.complexity_class,
            analysis=analysis.model_dump(mode="json"),
            selected_model_id=decision.selected_model_id,
            selected_provider=decision.selected_provider,
            candidate_models=candidates,
            decision_reason=decision.reason[:500],
            estimated_cost_usd=selected.estimated_cost_usd if selected else None,
            escalation_number=escalation_number,
        )
        async with self._session() as session:
            session.add(row)
            await session.commit()
        return row.id

    async def reserve(
        self,
        policy: RoutingPolicy,
        *,
        decision_id: uuid.UUID,
        provider: str,
        model_id: str,
        amount: Decimal | None,
    ) -> uuid.UUID:
        """Hold the most a call could cost. Raises ``BudgetRefusedError`` if it doesn't fit.

        A transaction-scoped advisory lock makes "check, then hold" atomic per organization,
        so parallel workers can't both take the last of a budget.
        """
        row = ModelBudgetReservation(
            id=uuid.uuid4(),
            organization_id=self.organization_id,
            task_id=self.task_id,
            routing_decision_id=decision_id,
            provider=provider,
            model_id=model_id,
            reserved_usd=amount,
            status="reserved",
        )
        async with self._session() as session:
            if policy.has_budget:
                await session.execute(
                    text("SELECT pg_advisory_xact_lock(hashtext(:key))"),
                    {"key": f"naie-budget:{self.organization_id}"},
                )
                state = await budget_state(session, self.organization_id, self.task_id)
                refused = budget_rejections(policy, state, provider, amount)
                if refused:
                    raise BudgetRefusedError(refused)
            session.add(row)
            await session.commit()
        return row.id

    async def settle(
        self, reservation_id: uuid.UUID, *, actual: Decimal | None, released: bool = False
    ) -> None:
        async with self._session() as session:
            await session.execute(
                update(ModelBudgetReservation)
                .where(
                    ModelBudgetReservation.id == reservation_id,
                    ModelBudgetReservation.status == "reserved",
                )
                .values(
                    status="released" if released else "settled",
                    actual_usd=actual,
                    settled_at=datetime.now(UTC),
                )
            )
            await session.commit()

    async def record_attempt(self, decision_id: uuid.UUID, attempt: AttemptRecord) -> None:
        async with self._session() as session:
            session.add(
                ModelExecutionAttempt(
                    organization_id=self.organization_id,
                    routing_decision_id=decision_id,
                    task_id=self.task_id,
                    model_id=attempt.model_id[:80],
                    provider=attempt.provider,
                    attempt_number=attempt.number,
                    status=attempt.status,
                    input_tokens=attempt.input_tokens,
                    output_tokens=attempt.output_tokens,
                    estimated_cost_usd=attempt.cost.amount_usd,
                    cost_status=attempt.cost.status,
                    latency_ms=attempt.latency_ms,
                    failure_code=attempt.failure_code[:60] if attempt.failure_code else None,
                    evaluation_score=attempt.evaluation_score,
                    evaluation_reason=attempt.evaluation_reason,
                    escalation_reason=attempt.escalation_reason,
                    started_at=attempt.started_at,
                    completed_at=datetime.now(UTC),
                )
            )
            await session.commit()
