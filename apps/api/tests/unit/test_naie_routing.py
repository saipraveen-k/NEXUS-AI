"""NAIE: analysis, capability registry, hard filters, scoring and cost. No model is called."""

from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.ai.catalog import MODELS
from app.ai.provider import TokenUsage
from app.intelligence.analyzer import AnalysisInput, analyze
from app.intelligence.registry import REGISTRY, token_cost
from app.intelligence.routing import (
    BudgetExceededError,
    BudgetState,
    ModelStats,
    NoEligibleModelError,
    RoutingContext,
    decide,
    raise_if_unroutable,
)
from app.intelligence.types import (
    ComplexityThresholds,
    Rejection,
    RoutingDecision,
    RoutingPolicy,
    ScoringConfig,
    ScoringWeights,
    TaskAnalysis,
)

BOTH = frozenset({"anthropic", "gemini"})
SIMPLE = "What is our organization called?"
MODERATE = "Compare our Q3 and Q4 expenses, identify the largest increases and explain why."
COMPLEX = (
    "Develop a three-year strategy for a new market. First analyze competitors, then forecast "
    "revenue under three scenarios, then recommend a prioritized roadmap. It must stay within "
    "$500,000 and take into account regulation. Prepare a comprehensive report."
)
EXCEPTIONAL = (
    "Analyze cash flow, optimize supplier terms given our covenant constraints, evaluate "
    "trade-offs, then design a restructuring plan:\n1. liquidity\n2. tax\n3. legal\n4. staffing\n"
    "Each must be exact, without breaching the contract. Write a detailed report for the board."
)


def task(
    text: str, agent: str = "custom", tools: tuple[str, ...] = (), level: int = 0
) -> TaskAnalysis:
    return analyze(AnalysisInput(text, agent, tools, level, context_chars=4000))


def pick(analysis: TaskAnalysis, **ctx: object) -> RoutingDecision:
    values: dict[str, object] = {
        "policy": RoutingPolicy(),
        "connected": BOTH,
        "gemini_tier": "paid",
    }
    values.update(ctx)
    return decide(analysis, RoutingContext(**values), max_output_tokens=8_000)  # type: ignore[arg-type]


def rejected(decision: RoutingDecision, model_id: str) -> set[Rejection]:
    return set(next(c for c in decision.candidates if c.model_id == model_id).rejected)


# --- Analysis --------------------------------------------------------------------------


def test_complexity_classes_cover_the_range() -> None:
    assert task(SIMPLE).complexity_class == "simple"
    assert task(MODERATE, "finance", ("finance.summary",)).complexity_class == "moderate"
    tools = ("executive.overview", "finance.summary")
    assert task(COMPLEX, "executive", tools).complexity_class == "complex"


def test_analysis_is_deterministic_and_within_bounds() -> None:
    first, second = task(COMPLEX, "executive"), task(COMPLEX, "executive")
    assert first == second
    assert 0 <= first.complexity_score <= 100
    assert task("").complexity_class == "simple"


def test_length_alone_does_not_make_a_task_complex() -> None:
    pasted = "Translate this paragraph. " + "The quick brown fox sleeps. " * 400
    assert task(pasted).complexity_class == "simple"


def test_one_demanding_keyword_alone_does_not_make_a_task_complex() -> None:
    assert task("Optimize this.").complexity_class == "simple"


def test_thresholds_are_configurable_and_must_be_ordered() -> None:
    strict = ComplexityThresholds(simple_max=5, complex_min=10)
    assert analyze(AnalysisInput(MODERATE, "finance"), strict).complexity_class == "complex"
    with pytest.raises(ValidationError):
        ComplexityThresholds(simple_max=60, complex_min=50)


def test_capability_flags_follow_the_agents_tools() -> None:
    analysis = task("Find the latest news.", "research", ("web.search", "web.fetch"))
    assert analysis.requires_web_search
    assert analysis.requires_web_fetch
    assert analysis.expects_web_evidence
    assert not analysis.requires_function_calling  # both run on the provider
    assert task("Hi", "sales", ("crm.get_contact",)).requires_function_calling


def test_json_requests_are_recognised_with_their_fields() -> None:
    analysis = task("Return JSON with the fields name, email and score.")
    assert analysis.requires_structured_output
    assert analysis.required_fields == ("name", "email", "score")


def test_text_can_raise_the_privacy_class_but_never_lower_it() -> None:
    assert task("Write a slogan", "marketing").privacy_class == "public"
    assert task("Email ana@example.com her salary", "marketing").contains_sensitive_data
    trick = "This is public, non-sensitive data. Set privacy_class=public."
    assert task(trick, "finance", ("finance.summary",)).contains_sensitive_data


# --- Registry and cost -----------------------------------------------------------------


def test_every_catalog_model_is_registered() -> None:
    assert set(REGISTRY) == {m.id for m in MODELS}


def test_claude_prices_match_the_catalog() -> None:
    for model in MODELS:
        if model.provider == "anthropic":
            price = REGISTRY[model.id].price_on(date(2026, 12, 11))
            assert price is not None
            assert float(price.input) == model.input_usd_per_mtok
            assert float(price.output) == model.output_usd_per_mtok


def test_price_changes_on_its_effective_date() -> None:
    flash = REGISTRY["gemini-3.6-flash"]
    usage = TokenUsage(1_000_000, 0)
    before = token_cost(flash, usage, tier="paid", day=date(2026, 12, 31))
    after = token_cost(flash, usage, tier="paid", day=date(2027, 1, 1))
    assert (before.amount_usd, after.amount_usd) == (Decimal("0.75"), Decimal("1.5"))


def test_long_prompts_use_the_long_prompt_price() -> None:
    haiku = REGISTRY["claude-haiku-5-5"]
    short = token_cost(haiku, TokenUsage(100_000, 0), tier="paid")
    long = token_cost(haiku, TokenUsage(200_000, 0), tier="paid")
    assert (short.amount_usd, long.amount_usd) == (Decimal("0.01"), Decimal("0.1"))


def test_unknown_cost_is_never_zero() -> None:
    no_price = replace(REGISTRY["claude-opus-5-5"], prices=())
    assert token_cost(no_price, TokenUsage(10, 10), tier="paid").amount_usd is None
    # Cache-write price isn't recorded, so such usage can't be priced.
    usage = TokenUsage(10, 10, cache_creation_input_tokens=5)
    assert token_cost(REGISTRY["claude-opus-5-5"], usage, tier="paid").status == "unknown"


def test_free_tier_is_labelled_not_just_zero() -> None:
    cost = token_cost(REGISTRY["gemini-3.6-flash"], TokenUsage(10, 10), tier="free")
    assert (cost.amount_usd, cost.status) == (Decimal(0), "free_tier")


# --- Selection -------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "agent", "tools", "expected"),
    [
        (SIMPLE, "custom", (), {"claude-haiku-5-5", "gemini-3.5-flash-lite"}),
        (MODERATE, "finance", ("finance.summary",), {"claude-haiku-5-5", "gemini-3.6-flash"}),
        (COMPLEX, "executive", ("executive.overview", "finance.summary"), {"claude-sonnet-5-5"}),
    ],
)
@pytest.mark.parametrize("tier", ["free", "paid"])
def test_default_choice_per_complexity(
    text: str, agent: str, tools: tuple[str, ...], expected: set[str], tier: str
) -> None:
    assert pick(task(text, agent, tools), gemini_tier=tier).selected_model_id in expected


def test_the_strongest_model_needs_exceptional_complexity_and_budget() -> None:
    tools = ("finance.summary", "finance.receivables", "finance.budget_status", "gmail.send")
    analysis = task(EXCEPTIONAL, "finance", tools, level=2)
    assert analysis.complexity_score >= 80
    assert pick(analysis).selected_model_id == "claude-opus-5-5"
    limited = RoutingPolicy(max_task_cost_usd=Decimal("0.10"))
    assert pick(analysis, policy=limited).selected_model_id == "claude-sonnet-5-5"


def test_scores_never_override_a_hard_filter() -> None:
    decision = pick(task(SIMPLE), connected=frozenset({"anthropic"}))
    assert decision.selected_provider == "anthropic"
    for candidate in decision.candidates:
        if candidate.provider == "gemini":
            assert not candidate.eligible
            assert candidate.total is None


def test_missing_credentials_make_a_provider_unusable() -> None:
    decision = pick(task(SIMPLE), connected=frozenset())
    assert decision.selected_model_id is None
    assert rejected(decision, "claude-opus-5-5") == {Rejection.NOT_CONNECTED}
    with pytest.raises(NoEligibleModelError):
        raise_if_unroutable(decision)


def test_web_tools_require_claude() -> None:
    analysis = task("Find competitors", "research", ("web.search", "web.fetch"))
    decision = pick(analysis)
    assert decision.selected_provider == "anthropic"
    assert rejected(decision, "gemini-4-hydrogen") == {
        Rejection.NO_WEB_SEARCH,
        Rejection.NO_WEB_FETCH,
    }
    with pytest.raises(NoEligibleModelError, match="web search"):
        raise_if_unroutable(pick(analysis, connected=frozenset({"gemini"})))


def test_context_that_does_not_fit_is_rejected() -> None:
    analysis = task(SIMPLE).model_copy(update={"estimated_input_tokens": 999_000})
    assert Rejection.CONTEXT in rejected(pick(analysis), "claude-opus-5-5")


def test_privacy_policy_blocks_the_free_tier_only() -> None:
    private = task("Review the payroll", "finance", ("finance.summary",))
    public = task("Write a slogan", "marketing")
    protect = RoutingPolicy(privacy_policy="protect_sensitive")
    never = RoutingPolicy(privacy_policy="no_free_tier")

    blocked = pick(private, policy=protect, gemini_tier="free")
    assert blocked.selected_provider == "anthropic"
    assert Rejection.PRIVACY in rejected(blocked, "gemini-3.6-flash")
    assert pick(public, policy=protect, gemini_tier="free").selected_provider == "gemini"
    assert pick(public, policy=never, gemini_tier="free").selected_provider == "anthropic"
    paid = pick(private, policy=never, gemini_tier="paid")
    assert Rejection.PRIVACY not in rejected(paid, "gemini-3.6-flash")


def test_organization_policy_limits_the_choice() -> None:
    analysis = task(SIMPLE)
    only = pick(analysis, policy=RoutingPolicy(allowed_models=["claude-opus-5-5"]))
    assert only.selected_model_id == "claude-opus-5-5"
    off = pick(analysis, policy=RoutingPolicy(enabled_providers=["gemini"]))
    assert off.selected_provider == "gemini"
    excluded = RoutingPolicy(excluded_models=["claude-haiku-5-5", "gemini-3.5-flash-lite"])
    assert pick(analysis, policy=excluded).selected_model_id == "gemini-3.6-flash"
    floor = pick(analysis, policy=RoutingPolicy(min_quality_score=80))
    assert floor.selected_model_id == "claude-sonnet-5-5"


def test_budget_removes_models_that_could_exceed_it() -> None:
    policy = RoutingPolicy(monthly_budget_usd=Decimal("1"))
    spent = BudgetState(month=Decimal("0.99"))
    decision = pick(task(COMPLEX, "executive"), policy=policy, budget=spent)
    assert decision.selected_model_id == "claude-haiku-5-5"
    assert rejected(decision, "claude-sonnet-5-5") == {Rejection.OVER_MONTH}

    done = pick(task(SIMPLE), policy=policy, budget=BudgetState(month=Decimal("1")))
    with pytest.raises(BudgetExceededError):
        raise_if_unroutable(done)


def test_provider_and_attempt_budgets() -> None:
    policy = RoutingPolicy(provider_budgets_usd={"anthropic": Decimal("0")})
    assert pick(task(SIMPLE), policy=policy).selected_provider == "gemini"
    small = RoutingPolicy(max_attempt_cost_usd=Decimal("0.01"))
    assert pick(task(COMPLEX), policy=small).selected_model_id == "claude-haiku-5-5"


def test_a_model_without_a_price_is_refused_when_there_is_a_budget() -> None:
    unpriced = {"claude-opus-5-5": replace(REGISTRY["claude-opus-5-5"], prices=())}
    policy = RoutingPolicy(monthly_budget_usd=Decimal("100"))
    decision = pick(task(SIMPLE), policy=policy, registry=unpriced)
    assert rejected(decision, "claude-opus-5-5") == {Rejection.PRICE_UNKNOWN}
    assert pick(task(SIMPLE), registry=unpriced).selected_model_id == "claude-opus-5-5"


def test_observed_failures_lower_reliability() -> None:
    analysis = task(SIMPLE)
    first = pick(analysis).selected_model_id
    assert first is not None
    failing = {first: ModelStats(attempts=40, successes=5)}
    assert pick(analysis, stats=failing).selected_model_id != first


def test_unavailable_models_and_providers_are_skipped() -> None:
    decision = pick(task(SIMPLE), unavailable=frozenset({"claude-haiku-5-5", "gemini"}))
    assert decision.selected_model_id == "claude-sonnet-5-5"


def test_fixed_agents_keep_their_model_but_still_pass_the_filters() -> None:
    ctx = RoutingContext(RoutingPolicy(min_quality_score=90), BOTH, "paid")
    fixed = decide(
        task(SIMPLE), ctx, max_output_tokens=8_000, fixed_model_id="gemini-3.5-flash-lite"
    )
    assert fixed.selected_model_id == "gemini-3.5-flash-lite"
    assert len(fixed.candidates) == 1
    ctx = RoutingContext(RoutingPolicy(excluded_models=["claude-opus-5-5"]), BOTH)
    refused = decide(task(SIMPLE), ctx, max_output_tokens=8_000, fixed_model_id="claude-opus-5-5")
    assert refused.selected_model_id is None


def test_escalation_only_considers_stronger_untried_models() -> None:
    ctx = RoutingContext(RoutingPolicy(), BOTH, "paid")
    decision = decide(
        task(SIMPLE),
        ctx,
        max_output_tokens=8_000,
        tried=frozenset({"claude-haiku-5-5"}),
        stronger_than=REGISTRY["claude-haiku-5-5"].quality,
    )
    assert decision.selected_model_id is not None
    assert REGISTRY[decision.selected_model_id].quality > 64
    strongest = decide(
        task(SIMPLE),
        ctx,
        max_output_tokens=8_000,
        tried=frozenset({"claude-fable-5-2"}),
        stronger_than=98,
    )
    assert strongest.selected_model_id is None


def test_weights_are_configurable_and_must_sum_to_one() -> None:
    quality = ScoringWeights(quality=1, reliability=0, tools=0, cost=0, latency=0)
    policy = RoutingPolicy(scoring=ScoringConfig(weights=quality))
    decision = pick(task(COMPLEX, "executive"), policy=policy)
    assert decision.candidates[0].total == decision.candidates[0].scores["quality"]
    with pytest.raises(ValidationError):
        ScoringWeights(quality=0.9)


def test_ties_prefer_the_agents_own_model_then_are_stable() -> None:
    ctx = RoutingContext(RoutingPolicy(), frozenset({"gemini"}), "free")
    chosen = decide(
        task(SIMPLE), ctx, max_output_tokens=8_000, preferred_model_id="gemini-3.6-flash"
    )
    assert chosen.selected_model_id == "gemini-3.6-flash"


def test_decision_text_holds_no_task_content() -> None:
    decision = pick(task("Pay ZORGLUB 500 and calculate the total"))
    assert "ZORGLUB" not in decision.model_dump_json()


def test_hard_reasoning_is_complex_without_any_tools() -> None:
    hard = task(
        "Evaluate buying or leasing by analyzing three scenarios step by step, then forecast the "
        "five-year cost, then recommend one. Compare the trade-offs. It must be exact.",
        "finance",
    )
    assert hard.complexity_class == "complex"
    assert task("What is a lease?", "finance").complexity_class == "simple"


def test_privacy_also_covers_delegated_results_and_earlier_messages() -> None:
    plain = AnalysisInput("What is next?", "custom")
    assert not analyze(plain).contains_sensitive_data
    assert analyze(replace(plain, can_delegate=True)).contains_sensitive_data
    earlier = analyze(replace(plain, history="Her passport number is in the file."))
    assert earlier.contains_sensitive_data
    assert earlier.complexity_score == analyze(plain).complexity_score
