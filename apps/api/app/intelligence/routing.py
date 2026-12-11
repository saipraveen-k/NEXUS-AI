"""Adaptive routing: hard filters first, then a weighted score over what is left.

A score can never bring back a model that a filter removed. Pure functions: the caller supplies
everything that has to be looked up.
"""

import math
from dataclasses import dataclass, field
from decimal import Decimal

from app.ai.provider import TokenUsage
from app.core.errors import AppError
from app.intelligence.registry import (
    REGISTRY,
    WEB_SEARCH_MAX_USES,
    BillingTier,
    ModelCapability,
    billing_tier,
    token_cost,
)
from app.intelligence.types import (
    Candidate,
    Rejection,
    RoutingDecision,
    RoutingPolicy,
    TaskAnalysis,
)

# The quality rating a task of each class calls for. Above it, extra quality earns nothing, so
# cheaper models win simple work; below it the quality score drops steeply.
TARGET_QUALITY = {"simple": 40, "moderate": 60, "complex": 85}
EXCEPTIONAL_SCORE = 80  # complex tasks at or above this call for the strongest class
EXCEPTIONAL_TARGET = 94
_QUALITY_PENALTY = 6
# Models this close to the class target are adequate; the rest are used only if none is.
_ADEQUATE_MARGIN = 8
_LATENCY_SCORE = {"fast": 100.0, "medium": 65.0, "slow": 35.0}
# Observed latency counts only after this many attempts.
MIN_LATENCY_SAMPLES = 5
# Reliability starts at 90 and moves as real results come in.
_PRIOR_SUCCESSES, _PRIOR_ATTEMPTS = 9, 10

REASON_TEXT: dict[Rejection, str] = {
    Rejection.NOT_CONNECTED: "its provider isn't connected",
    Rejection.UNAVAILABLE: "it is temporarily unavailable",
    Rejection.DEPRECATED: "it is deprecated",
    Rejection.PROVIDER_DISABLED: "the organization turned its provider off",
    Rejection.NOT_ALLOWED: "it isn't on the organization's model list",
    Rejection.EXCLUDED: "the organization excluded it",
    Rejection.NO_FUNCTIONS: "it can't use the agent's tools",
    Rejection.NO_WEB_SEARCH: "it can't run web search",
    Rejection.NO_WEB_FETCH: "it can't read web pages",
    Rejection.NO_STRUCTURED: "it can't return structured output",
    Rejection.NO_VISION: "it can't read images",
    Rejection.CONTEXT: "the conversation is too long for it",
    Rejection.PRIVACY: "the privacy policy doesn't allow its free tier here",
    Rejection.QUALITY: "its quality rating is too low",
    Rejection.PRICE_UNKNOWN: "its price is unknown, so the budget can't be checked",
    Rejection.OVER_ATTEMPT: "it could exceed the limit for one call",
    Rejection.OVER_TASK: "it could exceed the task budget",
    Rejection.OVER_MONTH: "it could exceed the monthly budget",
    Rejection.OVER_PROVIDER: "it could exceed the provider's monthly budget",
    Rejection.TRIED: "it was already tried",
}


class NoEligibleModelError(AppError):
    status_code = 409
    code = "no_eligible_model"


class BudgetExceededError(AppError):
    status_code = 403
    code = "ai_budget_exceeded"


@dataclass(frozen=True, slots=True)
class BudgetState:
    """Spent plus reserved so far, in USD."""

    month: Decimal = Decimal(0)
    task: Decimal = Decimal(0)
    by_provider: dict[str, Decimal] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ModelStats:
    attempts: int
    successes: int
    average_latency_ms: float | None = None


@dataclass(frozen=True, slots=True)
class RoutingContext:
    policy: RoutingPolicy
    connected: frozenset[str]
    gemini_tier: BillingTier = "free"
    # Models or providers to skip for now (open circuit, rejected credentials).
    unavailable: frozenset[str] = frozenset()
    budget: BudgetState = field(default_factory=BudgetState)
    stats: dict[str, ModelStats] = field(default_factory=dict)
    registry: dict[str, ModelCapability] = field(default_factory=lambda: REGISTRY)


def target_quality(analysis: TaskAnalysis) -> int:
    if analysis.complexity_class == "complex" and analysis.complexity_score >= EXCEPTIONAL_SCORE:
        return EXCEPTIONAL_TARGET
    return TARGET_QUALITY[analysis.complexity_class]


def budget_rejections(
    policy: RoutingPolicy, budget: BudgetState, provider: str, amount: Decimal | None
) -> list[Rejection]:
    if not policy.has_budget:
        return []
    if amount is None:
        return [Rejection.PRICE_UNKNOWN]
    found: list[Rejection] = []
    if policy.max_attempt_cost_usd is not None and amount > policy.max_attempt_cost_usd:
        found.append(Rejection.OVER_ATTEMPT)
    if policy.max_task_cost_usd is not None and budget.task + amount > policy.max_task_cost_usd:
        found.append(Rejection.OVER_TASK)
    if policy.monthly_budget_usd is not None and budget.month + amount > policy.monthly_budget_usd:
        found.append(Rejection.OVER_MONTH)
    cap = policy.provider_budgets_usd.get(provider)
    if cap is not None and budget.by_provider.get(provider, Decimal(0)) + amount > cap:
        found.append(Rejection.OVER_PROVIDER)
    return found


def privacy_blocks(analysis: TaskAnalysis, policy: RoutingPolicy, tier: BillingTier) -> bool:
    """Free-tier content may be read and used for training by the provider."""
    if tier != "free":
        return False
    if policy.privacy_policy == "no_free_tier":
        return True
    return policy.privacy_policy == "protect_sensitive" and analysis.contains_sensitive_data


def _hard_filters(
    model: ModelCapability,
    analysis: TaskAnalysis,
    ctx: RoutingContext,
    max_output_tokens: int,
    *,
    fixed: bool,
) -> list[Rejection]:
    policy = ctx.policy
    tier = billing_tier(model.provider, ctx.gemini_tier)
    unavailable = model.id in ctx.unavailable or model.provider in ctx.unavailable
    off = policy.enabled_providers is not None and model.provider not in policy.enabled_providers
    unlisted = policy.allowed_models is not None and model.id not in policy.allowed_models
    tokens = analysis.estimated_input_tokens + max_output_tokens
    checks = {
        Rejection.NOT_CONNECTED: model.provider not in ctx.connected,
        Rejection.UNAVAILABLE: unavailable,
        Rejection.DEPRECATED: model.deprecated,
        Rejection.PROVIDER_DISABLED: off,
        Rejection.NOT_ALLOWED: unlisted,
        Rejection.EXCLUDED: model.id in policy.excluded_models,
        Rejection.NO_FUNCTIONS: analysis.requires_function_calling and not model.function_calling,
        Rejection.NO_WEB_SEARCH: analysis.requires_web_search and not model.web_search,
        Rejection.NO_WEB_FETCH: analysis.requires_web_fetch and not model.web_fetch,
        Rejection.NO_STRUCTURED: analysis.requires_structured_output
        and not model.structured_output,
        Rejection.NO_VISION: analysis.requires_vision and not model.vision,
        Rejection.CONTEXT: tokens > model.spec.context_window,
        Rejection.PRIVACY: privacy_blocks(analysis, policy, tier),
        # A fixed agent's model was chosen by a person; the minimum guides automatic choices.
        Rejection.QUALITY: not fixed and model.quality < policy.min_quality_score,
    }
    return [reason for reason, failed in checks.items() if failed]


def maximum_cost(
    model: ModelCapability, analysis: TaskAnalysis, max_output_tokens: int, tier: BillingTier
) -> Decimal | None:
    """Upper bound for one call: all estimated input, the full output allowance, every search."""
    return token_cost(
        model,
        TokenUsage(analysis.estimated_input_tokens, max_output_tokens),
        tier=tier,
        web_searches=WEB_SEARCH_MAX_USES if analysis.requires_web_search else 0,
    ).amount_usd


def _quality_score(model: ModelCapability, target: int) -> float:
    return max(0.0, 100.0 - _QUALITY_PENALTY * max(0, target - model.quality))


def _reliability_score(stats: ModelStats | None) -> float:
    attempts, successes = (stats.attempts, stats.successes) if stats else (0, 0)
    return 100.0 * (successes + _PRIOR_SUCCESSES) / (attempts + _PRIOR_ATTEMPTS)


def _latency_score(model: ModelCapability, stats: ModelStats | None) -> float:
    if stats and stats.attempts >= MIN_LATENCY_SAMPLES and stats.average_latency_ms is not None:
        # 1 s or less scores 100, 26 s or more scores 0.
        return max(0.0, min(100.0, 100 - 4 * (stats.average_latency_ms / 1000 - 1)))
    return _LATENCY_SCORE[model.latency]


def _cost_scores(costs: dict[str, Decimal | None]) -> dict[str, float]:
    """Free is 100. Paid is log-scaled from cheapest to dearest (0), and stays below free."""
    paid = [c for c in costs.values() if c]
    top = 80.0 if any(c == 0 for c in costs.values()) else 100.0
    scores: dict[str, float] = {}
    for model_id, cost in costs.items():
        if cost is None:
            scores[model_id] = 0.0
        elif cost == 0:
            scores[model_id] = 100.0
        elif min(paid) == max(paid):
            scores[model_id] = top
        else:
            span = math.log(float(max(paid) / min(paid)))
            scores[model_id] = top * (1 - math.log(float(cost / min(paid))) / span)
    return scores


def decide(
    analysis: TaskAnalysis,
    ctx: RoutingContext,
    *,
    max_output_tokens: int,
    preferred_model_id: str | None = None,
    fixed_model_id: str | None = None,
    tried: frozenset[str] = frozenset(),
    stronger_than: int | None = None,
) -> RoutingDecision:
    """Pick a model. ``fixed_model_id`` limits the choice to that model, filters included.

    ``stronger_than`` (a quality rating) is used when escalating.
    """
    expected = TokenUsage(analysis.estimated_input_tokens, analysis.estimated_output_tokens)
    candidates: list[Candidate] = []
    eligible: list[ModelCapability] = []
    for model in ctx.registry.values():
        if fixed_model_id is not None and model.id != fixed_model_id:
            continue
        tier = billing_tier(model.provider, ctx.gemini_tier)
        ceiling = maximum_cost(model, analysis, max_output_tokens, tier)
        rejected = _hard_filters(
            model, analysis, ctx, max_output_tokens, fixed=fixed_model_id is not None
        )
        rejected += budget_rejections(ctx.policy, ctx.budget, model.provider, ceiling)
        if model.id in tried:
            rejected.append(Rejection.TRIED)
        elif stronger_than is not None and model.quality <= stronger_than:
            rejected.append(Rejection.QUALITY)
        if not rejected:
            eligible.append(model)
        candidates.append(
            Candidate(
                model_id=model.id,
                provider=model.provider,
                eligible=not rejected,
                rejected=tuple(dict.fromkeys(rejected)),
                estimated_cost_usd=token_cost(model, expected, tier=tier).amount_usd,
                maximum_cost_usd=ceiling,
            )
        )

    if not eligible:
        return RoutingDecision(
            selected_model_id=None,
            selected_provider=None,
            reason=_rejection_summary(candidates),
            candidates=tuple(candidates),
        )

    target = target_quality(analysis)
    if stronger_than is not None:
        target = max(target, stronger_than + 1)
    by_id = {c.model_id: c for c in candidates}
    cost_scores = _cost_scores({m.id: by_id[m.id].estimated_cost_usd for m in eligible})
    scored: list[Candidate] = []
    for model in eligible:
        stats = ctx.stats.get(model.id)
        scores = {
            "quality": _quality_score(model, target),
            "reliability": _reliability_score(stats),
            "tools": float(model.tool_fidelity) if analysis.requires_function_calling else 100.0,
            "cost": cost_scores[model.id],
            "latency": _latency_score(model, stats),
        }
        total = sum(getattr(ctx.policy.weights, name) * value for name, value in scores.items())
        scored.append(
            by_id[model.id].model_copy(
                update={
                    "scores": {k: round(v, 1) for k, v in scores.items()},
                    "total": round(total, 2),
                }
            )
        )
    # Ties go to the agent's own model, then to the model id, so a decision is reproducible.
    floor = TARGET_QUALITY[analysis.complexity_class] - _ADEQUATE_MARGIN
    ranked = sorted(
        scored,
        key=lambda c: (
            ctx.registry[c.model_id].quality < floor,
            -(c.total or 0),
            c.model_id != preferred_model_id,
            c.model_id,
        ),
    )
    best = ranked[0]
    return RoutingDecision(
        selected_model_id=best.model_id,
        selected_provider=best.provider,
        reason=_selection_summary(
            ctx.registry[best.model_id],
            best,
            analysis,
            len(scored),
            fixed=fixed_model_id is not None,
        ),
        candidates=(*ranked, *(c for c in candidates if not c.eligible)),
    )


def _selection_summary(
    model: ModelCapability, best: Candidate, analysis: TaskAnalysis, eligible: int, *, fixed: bool
) -> str:
    name = model.spec.display_name
    if fixed:
        return f"{name} is the agent's fixed model and passed every check."
    task = f"{analysis.complexity_class} {analysis.category.replace('_', ' ')} task"
    if eligible == 1:
        return f"{name} was the only eligible model for this {task}."
    strongest = sorted(best.scores.items(), key=lambda kv: -kv[1])[:2]
    strengths = ", ".join(f"{k} {v:.0f}" for k, v in strongest)
    return (
        f"{name} ranked first of {eligible} eligible models for this {task} "
        f"(complexity {analysis.complexity_score:.0f}; {strengths})."
    )


def _rejection_summary(candidates: list[Candidate]) -> str:
    if not candidates:
        return "The model isn't registered."
    counts: dict[Rejection, int] = {}
    for candidate in candidates:
        for reason in candidate.rejected:
            counts[reason] = counts.get(reason, 0) + 1
    top = sorted(counts, key=lambda r: -counts[r])[:3]
    if len(candidates) == 1:
        return f"The agent's model can't be used: {'; '.join(REASON_TEXT[r] for r in top)}."
    detail = "; ".join(f"{REASON_TEXT[r]} ({counts[r]} of {len(candidates)})" for r in top)
    return f"No model can take this task: {detail}."


def raise_if_unroutable(decision: RoutingDecision) -> None:
    if decision.selected_model_id is not None:
        return
    if decision.blocked_by_budget:
        raise BudgetExceededError(f"The AI budget doesn't allow this call. {decision.reason}")
    raise NoEligibleModelError(decision.reason)
