"""Model routing: policy management, history and measured results.

Queries filter by organization explicitly; row-level security enforces it a second time.
"""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from pydantic import ValidationError
from sqlalchemy import Integer, case, cast, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.prompts import build_system_prompt
from app.ai.provider import ModelProvider
from app.ai.router import connected_providers
from app.core.errors import AppError, ConflictError, NotFoundError
from app.intelligence.analyzer import AnalysisInput, analyze
from app.intelligence.failover import CircuitBreaker
from app.intelligence.registry import REGISTRY, BillingTier, Price, billing_tier, today
from app.intelligence.routing import REASON_TEXT, RoutingContext, decide
from app.intelligence.store import active_policy, budget_state, model_stats
from app.intelligence.types import MAX_ESCALATIONS_LIMIT, Rejection
from app.models.agent import Agent, AgentStatus, AgentVersion
from app.models.intelligence import (
    ModelBudgetReservation,
    ModelExecutionAttempt,
    ModelRoutingDecision,
    ModelRoutingPolicy,
)
from app.schemas.agents import AgentLimits
from app.schemas.intelligence import (
    AttemptOut,
    BudgetOut,
    CandidateOut,
    DecisionDetailOut,
    DecisionOut,
    DecisionPage,
    IntelligenceStatusOut,
    MetricsOut,
    ModelMetricsOut,
    PolicyOut,
    PolicySettings,
    PolicyUpdate,
    PreviewIn,
    PreviewOut,
    PriceOut,
    ProviderOut,
    RegistryModelOut,
)
from app.services import audit
from app.services.plans import month_bounds
from app.tools.builtin import TOOLS

if TYPE_CHECKING:
    from app.api.deps import OrgContext, RequestContext

PROVIDERS = sorted({m.provider for m in REGISTRY.values()})
MODEL_FIELDS = tuple(PolicySettings.model_fields)


class PolicyInvalidError(AppError):
    status_code = 422
    code = "validation_error"


# --- Policies --------------------------------------------------------------------------


def _policy_out(row: ModelRoutingPolicy) -> PolicyOut:
    return PolicyOut.model_validate(row)


def _columns(settings: PolicySettings) -> dict[str, Any]:
    """Column values. Amounts inside JSON are stored as strings to stay exact."""
    values = {field: getattr(settings, field) for field in MODEL_FIELDS}
    values["provider_budgets_usd"] = {k: str(v) for k, v in settings.provider_budgets_usd.items()}
    values["scoring"] = settings.scoring.model_dump(mode="json", exclude_none=True)
    return values


async def list_policies(session: AsyncSession, organization_id: uuid.UUID) -> list[PolicyOut]:
    rows = await session.scalars(
        select(ModelRoutingPolicy)
        .where(ModelRoutingPolicy.organization_id == organization_id)
        .order_by(ModelRoutingPolicy.is_active.desc(), ModelRoutingPolicy.name)
    )
    return [_policy_out(row) for row in rows]


async def _require_free_name(
    session: AsyncSession, organization_id: uuid.UUID, name: str, policy_id: uuid.UUID | None
) -> None:
    taken = await session.scalar(
        select(ModelRoutingPolicy.id).where(
            ModelRoutingPolicy.organization_id == organization_id, ModelRoutingPolicy.name == name
        )
    )
    if taken is not None and taken != policy_id:
        raise ConflictError("A policy with this name already exists.")


async def _deactivate_others(
    session: AsyncSession, organization_id: uuid.UUID, keep: uuid.UUID
) -> None:
    await session.execute(
        update(ModelRoutingPolicy)
        .where(
            ModelRoutingPolicy.organization_id == organization_id,
            ModelRoutingPolicy.id != keep,
            ModelRoutingPolicy.is_active,
        )
        .values(is_active=False, version=ModelRoutingPolicy.version + 1)
    )


async def create_policy(
    session: AsyncSession, *, org: "OrgContext", data: PolicySettings, ctx: "RequestContext"
) -> PolicyOut:
    await _require_free_name(session, org.organization_id, data.name, None)
    row = ModelRoutingPolicy(
        id=uuid.uuid4(),
        organization_id=org.organization_id,
        version=1,
        updated_by_id=org.principal.user_id,
        **_columns(data),
    )
    if row.is_active:
        await _deactivate_others(session, org.organization_id, row.id)
    session.add(row)
    audit.record(
        session,
        action="ai_policy.created",
        ctx=ctx,
        actor_user_id=org.principal.user_id,
        organization_id=org.organization_id,
        resource_type="model_routing_policy",
        resource_id=row.id,
        details=data.model_dump(mode="json"),
    )
    await session.commit()
    await session.refresh(row)
    return _policy_out(row)


async def update_policy(
    session: AsyncSession,
    *,
    org: "OrgContext",
    policy_id: uuid.UUID,
    data: PolicyUpdate,
    ctx: "RequestContext",
) -> PolicyOut:
    row = await session.scalar(
        select(ModelRoutingPolicy)
        .where(
            ModelRoutingPolicy.id == policy_id,
            ModelRoutingPolicy.organization_id == org.organization_id,
        )
        .with_for_update()
    )
    if row is None:
        raise NotFoundError("Policy not found.")
    if row.version != data.expected_version:
        raise ConflictError(
            "Someone else changed this policy. Reload it and try again.", code="policy_changed"
        )
    current = {field: getattr(row, field) for field in MODEL_FIELDS}
    try:
        settings = PolicySettings.model_validate({**current, **data.changes})
    except ValidationError as exc:
        raise PolicyInvalidError(
            exc.errors()[0]["msg"].removeprefix("Value error, "),
            details=[
                {"loc": list(e["loc"]), "msg": e["msg"], "type": e["type"]} for e in exc.errors()
            ],
        ) from exc
    await _require_free_name(session, org.organization_id, settings.name, row.id)
    columns = _columns(settings)
    changed = sorted(field for field, value in columns.items() if current[field] != value)
    if not changed:
        return _policy_out(row)
    if settings.is_active:
        await _deactivate_others(session, org.organization_id, row.id)
    for field in changed:
        setattr(row, field, columns[field])
    row.version += 1
    row.updated_by_id = org.principal.user_id
    sent = settings.model_dump(mode="json")
    audit.record(
        session,
        action="ai_policy.updated",
        ctx=ctx,
        actor_user_id=org.principal.user_id,
        organization_id=org.organization_id,
        resource_type="model_routing_policy",
        resource_id=row.id,
        details={"version": row.version, "changes": {field: sent[field] for field in changed}},
    )
    await session.commit()
    await session.refresh(row)
    return _policy_out(row)


# --- Status and registry ---------------------------------------------------------------


async def _open_circuits(breaker: CircuitBreaker) -> frozenset[str]:
    return await breaker.unavailable([*REGISTRY, *PROVIDERS])


async def _budget(session: AsyncSession, organization_id: uuid.UUID) -> BudgetOut:
    start, end = month_bounds(datetime.now(UTC))
    reservation = ModelBudgetReservation
    settled = (reservation.status == "settled") & reservation.actual_usd.is_not(None)
    pending = (reservation.status != "released") & reservation.actual_usd.is_(None)
    held, spent, unknown = (
        await session.execute(
            select(
                func.coalesce(func.sum(reservation.reserved_usd).filter(pending), 0),
                func.coalesce(func.sum(reservation.actual_usd).filter(settled), 0),
                func.count().filter(
                    reservation.status == "settled", reservation.actual_usd.is_(None)
                ),
            ).where(reservation.organization_id == organization_id, reservation.created_at >= start)
        )
    ).one()
    state = await budget_state(session, organization_id)
    policy = await active_policy(session, organization_id)
    return BudgetOut(
        period_start=start,
        period_end=end,
        spent_usd=Decimal(spent or 0),
        held_usd=Decimal(held or 0),
        unknown_cost_calls=unknown,
        limit_usd=policy.monthly_budget_usd,
        by_provider=state.by_provider,
    )


async def status(
    session: AsyncSession,
    *,
    organization_id: uuid.UUID,
    provider: ModelProvider,
    breaker: CircuitBreaker,
    enabled: bool,
    gemini_tier: BillingTier,
) -> IntelligenceStatusOut:
    policies = await list_policies(session, organization_id)
    connected = connected_providers(provider)
    open_circuits = await _open_circuits(breaker)
    modes: dict[str, int] = {
        mode: count
        for mode, count in (
            await session.execute(
                select(AgentVersion.routing_mode, func.count())
                .join(Agent, Agent.id == AgentVersion.agent_id)
                .where(
                    Agent.organization_id == organization_id,
                    Agent.status == AgentStatus.ACTIVE,
                    AgentVersion.version == Agent.current_version,
                )
                .group_by(AgentVersion.routing_mode)
            )
        ).all()
    }
    return IntelligenceStatusOut(
        enabled=enabled,
        policy=next((p for p in policies if p.is_active), None),
        providers=[
            ProviderOut(
                id=name,
                connected=name in connected,
                billing_tier=billing_tier(name, gemini_tier),
                paused=name in open_circuits,
            )
            for name in PROVIDERS
        ],
        budget=await _budget(session, organization_id),
        adaptive_agents=modes.get("adaptive", 0),
        fixed_agents=modes.get("fixed", 0),
        max_escalations_limit=MAX_ESCALATIONS_LIMIT,
    )


def _price_out(price: Price | None) -> PriceOut | None:
    if price is None:
        return None
    return PriceOut(
        effective_from=price.effective_from,
        input_usd_per_mtok=price.input,
        output_usd_per_mtok=price.output,
        source=price.source,
    )


async def list_models(
    session: AsyncSession,
    *,
    organization_id: uuid.UUID,
    provider: ModelProvider,
    breaker: CircuitBreaker,
    gemini_tier: BillingTier,
) -> list[RegistryModelOut]:
    policy = await active_policy(session, organization_id)
    connected = connected_providers(provider)
    open_circuits = await _open_circuits(breaker)
    day = today()
    out: list[RegistryModelOut] = []
    for model in REGISTRY.values():
        providers, allowed = policy.enabled_providers, policy.allowed_models
        checks = {
            Rejection.NOT_CONNECTED: model.provider not in connected,
            Rejection.PROVIDER_DISABLED: providers is not None and model.provider not in providers,
            Rejection.NOT_ALLOWED: allowed is not None and model.id not in allowed,
            Rejection.EXCLUDED: model.id in policy.excluded_models,
            Rejection.PRIVACY: policy.privacy_policy == "no_free_tier"
            and billing_tier(model.provider, gemini_tier) == "free",
            Rejection.QUALITY: model.quality < policy.min_quality_score,
            Rejection.UNAVAILABLE: bool({model.id, model.provider} & open_circuits),
        }
        reason = next((r for r, failed in checks.items() if failed), None)
        later = sorted(
            (p for p in model.prices if p.effective_from > day), key=lambda p: p.effective_from
        )
        out.append(
            RegistryModelOut(
                id=model.id,
                display_name=model.spec.display_name,
                provider=model.provider,
                available=reason is None,
                unavailable_reason=REASON_TEXT[reason] if reason else None,
                quality=model.quality,
                latency=model.latency,
                context_window=model.spec.context_window,
                max_output_tokens=model.spec.max_output_tokens,
                efforts=list(model.spec.efforts),
                function_calling=model.function_calling,
                structured_output=model.structured_output,
                vision=model.vision,
                web_search=model.web_search,
                web_fetch=model.web_fetch,
                billing_tier=billing_tier(model.provider, gemini_tier),
                price=_price_out(model.price_on(day)),
                next_price=_price_out(later[0] if later else None),
                deprecated=model.deprecated,
                verified_on=model.verified_on,
            )
        )
    return out


# --- History ---------------------------------------------------------------------------


def _decision_values(
    row: ModelRoutingDecision, attempts: list[ModelExecutionAttempt]
) -> dict[str, Any]:
    last = max(attempts, key=lambda a: a.attempt_number, default=None)
    return {
        "id": row.id,
        "created_at": row.created_at,
        "task_id": row.task_id,
        "agent_name": row.agent_name,
        "routing_mode": row.routing_mode,
        "trigger": row.trigger,
        "complexity_score": float(row.complexity_score),
        "complexity_class": row.complexity_class,
        "category": row.analysis.get("category", ""),
        "selected_model_id": row.selected_model_id,
        "selected_provider": row.selected_provider,
        "decision_reason": row.decision_reason,
        "estimated_cost_usd": row.estimated_cost_usd,
        "attempts": len(attempts),
        "outcome": last.status if last else None,
    }


async def _attempts_for(
    session: AsyncSession, decisions: list[ModelRoutingDecision]
) -> dict[uuid.UUID, list[ModelExecutionAttempt]]:
    found: dict[uuid.UUID, list[ModelExecutionAttempt]] = {d.id: [] for d in decisions}
    rows = await session.scalars(
        select(ModelExecutionAttempt)
        .where(ModelExecutionAttempt.routing_decision_id.in_(found))
        .order_by(ModelExecutionAttempt.attempt_number)
    )
    for row in rows:
        found[row.routing_decision_id].append(row)
    return found


async def list_decisions(
    session: AsyncSession,
    organization_id: uuid.UUID,
    *,
    limit: int,
    before: datetime | None,
    model_id: str | None,
    trigger: str | None,
    task_id: uuid.UUID | None,
) -> DecisionPage:
    query = select(ModelRoutingDecision).where(
        ModelRoutingDecision.organization_id == organization_id
    )
    if before is not None:
        query = query.where(ModelRoutingDecision.created_at < before)
    if model_id is not None:
        query = query.where(ModelRoutingDecision.selected_model_id == model_id)
    if trigger is not None:
        query = query.where(ModelRoutingDecision.trigger == trigger)
    if task_id is not None:
        query = query.where(ModelRoutingDecision.task_id == task_id)
    rows = list(
        await session.scalars(
            query.order_by(ModelRoutingDecision.created_at.desc()).limit(limit + 1)
        )
    )
    more, rows = len(rows) > limit, rows[:limit]
    attempts = await _attempts_for(session, rows)
    return DecisionPage(
        items=[DecisionOut(**_decision_values(r, attempts[r.id])) for r in rows],
        next_before=rows[-1].created_at if more else None,
    )


def _candidates_out(candidates: list[dict[str, Any]]) -> list[CandidateOut]:
    out: list[CandidateOut] = []
    for item in candidates:
        model = REGISTRY.get(item["model_id"])
        values = {k: v for k, v in item.items() if k != "rejected"}
        values["display_name"] = model.spec.display_name if model else item["model_id"]
        values["reasons"] = [REASON_TEXT[Rejection(code)] for code in item.get("rejected", ())]
        out.append(CandidateOut.model_validate(values))
    return out


async def get_decision(
    session: AsyncSession, organization_id: uuid.UUID, decision_id: uuid.UUID
) -> DecisionDetailOut:
    row = await session.scalar(
        select(ModelRoutingDecision).where(
            ModelRoutingDecision.id == decision_id,
            ModelRoutingDecision.organization_id == organization_id,
        )
    )
    if row is None:
        raise NotFoundError("Routing decision not found.")
    related = [row]
    if row.agent_run_id is not None:
        related = list(
            await session.scalars(
                select(ModelRoutingDecision)
                .where(ModelRoutingDecision.agent_run_id == row.agent_run_id)
                .order_by(ModelRoutingDecision.created_at)
            )
        )
    attempts = await _attempts_for(session, related)
    return DecisionDetailOut(
        **_decision_values(row, attempts[row.id]),
        policy_version=row.policy_version,
        escalation_number=row.escalation_number,
        analysis=row.analysis,
        candidates=_candidates_out(row.candidate_models),
        execution=[AttemptOut.model_validate(a) for a in attempts[row.id]],
        related=[DecisionOut(**_decision_values(r, attempts[r.id])) for r in related],
    )


async def metrics(session: AsyncSession, organization_id: uuid.UUID, *, days: int) -> MetricsOut:
    since = datetime.now(UTC) - timedelta(days=days)
    decision, attempt = ModelRoutingDecision, ModelExecutionAttempt
    recent = (decision.organization_id == organization_id, decision.created_at >= since)
    totals = (
        await session.execute(
            select(
                func.count(),
                func.count().filter(decision.routing_mode == "adaptive"),
                func.count().filter(decision.selected_model_id.is_(None)),
                func.count().filter(
                    decision.trigger == "escalation", decision.selected_model_id.is_not(None)
                ),
                func.count().filter(
                    decision.trigger == "failover", decision.selected_model_id.is_not(None)
                ),
            ).where(*recent)
        )
    ).one()
    complexity = (
        await session.execute(
            select(decision.complexity_class, decision.selected_model_id, func.count())
            .where(*recent, decision.trigger == "initial", decision.selected_model_id.is_not(None))
            .group_by(decision.complexity_class, decision.selected_model_id)
        )
    ).all()
    by_complexity: dict[str, dict[str, int]] = {}
    for name, model_id, count in complexity:
        by_complexity.setdefault(name, {})[str(model_id)] = count

    ok = attempt.status == "succeeded"
    unknown = case((attempt.cost_status == "unknown", 1), else_=0)
    rows = (
        await session.execute(
            select(
                attempt.model_id,
                attempt.provider,
                func.count(),
                func.count().filter(ok),
                func.count().filter(attempt.status == "failed"),
                func.count().filter(attempt.status == "cancelled"),
                func.avg(attempt.latency_ms).filter(ok),
                func.count(attempt.evaluation_score),
                func.count(attempt.evaluation_score).filter(attempt.evaluation_reason.is_(None)),
                func.coalesce(func.sum(attempt.input_tokens), 0),
                func.coalesce(func.sum(attempt.output_tokens), 0),
                func.coalesce(func.sum(attempt.estimated_cost_usd), 0),
                cast(func.sum(unknown), Integer),
            )
            .where(attempt.organization_id == organization_id, attempt.started_at >= since)
            .group_by(attempt.model_id, attempt.provider)
            .order_by(func.count().desc(), attempt.model_id)
        )
    ).all()
    models = [
        ModelMetricsOut(
            model_id=r[0],
            display_name=REGISTRY[r[0]].spec.display_name if r[0] in REGISTRY else r[0],
            provider=r[1],
            attempts=r[2],
            succeeded=r[3],
            failed=r[4],
            cancelled=r[5],
            average_latency_ms=float(r[6]) if r[6] is not None else None,
            evaluated=r[7],
            evaluation_passed=r[8],
            input_tokens=r[9],
            output_tokens=r[10],
            known_cost_usd=Decimal(r[11]),
            unknown_cost_calls=r[12],
        )
        for r in rows
    ]
    return MetricsOut(
        days=days,
        since=since,
        decisions=totals[0],
        adaptive_decisions=totals[1],
        rejected=totals[2],
        escalations=totals[3],
        failovers=totals[4],
        attempts=sum(m.attempts for m in models),
        succeeded=sum(m.succeeded for m in models),
        known_cost_usd=sum((m.known_cost_usd for m in models), Decimal(0)),
        unknown_cost_calls=sum(m.unknown_cost_calls for m in models),
        models=models,
        by_complexity=by_complexity,
    )


# --- Preview ---------------------------------------------------------------------------


async def preview(
    session: AsyncSession,
    *,
    organization_id: uuid.UUID,
    organization_name: str,
    data: PreviewIn,
    provider: ModelProvider,
    breaker: CircuitBreaker,
    gemini_tier: BillingTier,
) -> PreviewOut:
    """What routing would choose now. Calls no provider and writes nothing."""
    version: AgentVersion | None = None
    agent: Agent | None = None
    if data.agent_id is not None:
        found = (
            await session.execute(
                select(Agent, AgentVersion)
                .join(AgentVersion, AgentVersion.agent_id == Agent.id)
                .where(
                    Agent.id == data.agent_id,
                    Agent.organization_id == organization_id,
                    AgentVersion.version == Agent.current_version,
                )
            )
        ).one_or_none()
        if found is None:
            raise NotFoundError("Agent not found.")
        agent, version = found[0], found[1]
    policy = await active_policy(session, organization_id)
    limits = AgentLimits.model_validate(version.limits) if version else AgentLimits()
    tools = tuple(version.tools) if version else ()
    levels = [int(t.level) for name in tools if (t := TOOLS.get(name))]
    system = build_system_prompt(
        organization_name=organization_name,
        agent_name=agent.name if agent else "Agent",
        instructions=version.instructions if version else "",
    )
    analysis = analyze(
        AnalysisInput(
            text=data.input,
            agent_type=agent.agent_type.value if agent else "custom",
            tools=tools,
            max_tool_level=max(levels, default=0),
            can_delegate=agent is not None and agent.agent_type.value == "supervisor",
            context_chars=len(system),
            max_output_tokens=limits.max_output_tokens,
            max_steps=limits.max_steps,
        ),
        policy.scoring.thresholds,
    )
    fixed = version is not None and (
        version.routing_mode == "fixed" or policy.routing_mode == "fixed"
    )
    decision = decide(
        analysis,
        RoutingContext(
            policy=policy,
            connected=frozenset(connected_providers(provider)),
            gemini_tier=gemini_tier,
            unavailable=await _open_circuits(breaker),
            budget=await budget_state(session, organization_id),
            stats=await model_stats(session, organization_id),
        ),
        max_output_tokens=limits.max_output_tokens,
        preferred_model_id=version.model_id if version else None,
        fixed_model_id=version.model_id if version and fixed else None,
    )
    return PreviewOut(
        selected_model_id=decision.selected_model_id,
        selected_provider=decision.selected_provider,
        reason=decision.reason,
        analysis=analysis.model_dump(mode="json"),
        candidates=_candidates_out([c.model_dump(mode="json") for c in decision.candidates]),
        policy_version=policy.version,
    )
