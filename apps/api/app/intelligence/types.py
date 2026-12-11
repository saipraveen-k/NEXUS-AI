"""Validated values passed between the NAIE modules."""

import uuid
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

ComplexityClass = Literal["simple", "moderate", "complex"]
RoutingMode = Literal["adaptive", "fixed"]
Optimization = Literal["balanced", "quality", "cost", "speed"]
PrivacyPolicy = Literal["standard", "protect_sensitive", "no_free_tier"]
PrivacyClass = Literal["public", "internal", "confidential"]
Trigger = Literal["initial", "escalation", "failover", "reroute"]
CostStatus = Literal["calculated", "free_tier", "unknown"]

# Platform cap. An organization can set any value up to this.
MAX_ESCALATIONS_LIMIT = 3

Score = Annotated[float, Field(ge=0, le=100)]


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class ComplexityBreakdown(_Frozen):
    reasoning: Score
    steps: Score
    domain: Score
    tools: Score
    context: Score
    output: Score


class TaskAnalysis(_Frozen):
    """Deterministic reading of a task. A routing signal only: it authorizes nothing."""

    category: str
    intent: str
    complexity_score: Score
    complexity_class: ComplexityClass
    breakdown: ComplexityBreakdown
    privacy_class: PrivacyClass
    expected_steps: int = Field(ge=1)
    estimated_input_tokens: int = Field(ge=0)
    estimated_output_tokens: int = Field(ge=0)
    required_tools: tuple[str, ...] = ()
    required_fields: tuple[str, ...] = ()
    expects_web_evidence: bool = False
    requires_web_search: bool = False
    requires_web_fetch: bool = False
    requires_function_calling: bool = False
    requires_structured_output: bool = False
    requires_vision: bool = False
    requires_long_context: bool = False
    contains_sensitive_data: bool = False
    requires_high_accuracy: bool = False
    requires_deterministic_computation: bool = False


class ScoringWeights(_Frozen):
    quality: float = Field(default=0.35, ge=0, le=1)
    reliability: float = Field(default=0.25, ge=0, le=1)
    tools: float = Field(default=0.15, ge=0, le=1)
    cost: float = Field(default=0.15, ge=0, le=1)
    latency: float = Field(default=0.10, ge=0, le=1)

    @model_validator(mode="after")
    def _sum_to_one(self) -> Self:
        total = self.quality + self.reliability + self.tools + self.cost + self.latency
        if abs(total - 1) > 0.001:
            raise ValueError("Scoring weights must add up to 1.")
        return self


class ComplexityThresholds(_Frozen):
    simple_max: int = Field(default=34, ge=1, le=98)
    complex_min: int = Field(default=65, ge=2, le=99)

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if self.complex_min <= self.simple_max:
            raise ValueError("complex_min must be above simple_max.")
        return self


class ScoringConfig(_Frozen):
    """Optional overrides; unset parts use the optimization preset and the defaults."""

    weights: ScoringWeights | None = None
    thresholds: ComplexityThresholds = Field(default_factory=ComplexityThresholds)


WEIGHT_PRESETS: dict[Optimization, ScoringWeights] = {
    "balanced": ScoringWeights(),
    "quality": ScoringWeights(quality=0.55, reliability=0.25, tools=0.10, cost=0.05, latency=0.05),
    "cost": ScoringWeights(quality=0.25, reliability=0.20, tools=0.10, cost=0.40, latency=0.05),
    "speed": ScoringWeights(quality=0.25, reliability=0.20, tools=0.10, cost=0.10, latency=0.35),
}


class RoutingPolicy(BaseModel):
    """An organization's active policy, or the built-in default when it has none."""

    model_config = ConfigDict(frozen=True, from_attributes=True)

    id: uuid.UUID | None = None
    name: str = "Built-in default"
    version: int = 0
    routing_mode: RoutingMode = "adaptive"
    optimization: Optimization = "balanced"
    enabled_providers: list[str] | None = None  # None = every connected provider
    allowed_models: list[str] | None = None  # None = every model
    excluded_models: list[str] = Field(default_factory=list)
    monthly_budget_usd: Decimal | None = None
    max_task_cost_usd: Decimal | None = None
    max_attempt_cost_usd: Decimal | None = None
    provider_budgets_usd: dict[str, Decimal] = Field(default_factory=dict)
    escalation_enabled: bool = True
    max_escalations: int = Field(default=1, ge=0, le=MAX_ESCALATIONS_LIMIT)
    failover_enabled: bool = True
    min_quality_score: int = Field(default=0, ge=0, le=100)
    # Safe by default: free tiers may use what they are sent.
    privacy_policy: PrivacyPolicy = "protect_sensitive"
    scoring: ScoringConfig = Field(default_factory=ScoringConfig)

    @property
    def weights(self) -> ScoringWeights:
        return self.scoring.weights or WEIGHT_PRESETS[self.optimization]

    @property
    def has_budget(self) -> bool:
        return bool(
            self.monthly_budget_usd is not None
            or self.max_task_cost_usd is not None
            or self.max_attempt_cost_usd is not None
            or self.provider_budgets_usd
        )


class Rejection(StrEnum):
    NOT_CONNECTED = "provider_not_connected"
    UNAVAILABLE = "temporarily_unavailable"
    DEPRECATED = "deprecated"
    PROVIDER_DISABLED = "provider_disabled"
    NOT_ALLOWED = "model_not_allowed"
    EXCLUDED = "model_excluded"
    NO_FUNCTIONS = "no_function_calling"
    NO_WEB_SEARCH = "no_web_search"
    NO_WEB_FETCH = "no_web_fetch"
    NO_STRUCTURED = "no_structured_output"
    NO_VISION = "no_vision"
    CONTEXT = "context_too_large"
    PRIVACY = "privacy_free_tier"
    QUALITY = "below_minimum_quality"
    PRICE_UNKNOWN = "price_unknown"
    OVER_ATTEMPT = "over_attempt_limit"
    OVER_TASK = "over_task_budget"
    OVER_MONTH = "over_monthly_budget"
    OVER_PROVIDER = "over_provider_budget"
    TRIED = "already_tried"


BUDGET_REJECTIONS = frozenset(
    {
        Rejection.PRICE_UNKNOWN,
        Rejection.OVER_ATTEMPT,
        Rejection.OVER_TASK,
        Rejection.OVER_MONTH,
        Rejection.OVER_PROVIDER,
    }
)


class Candidate(_Frozen):
    model_id: str
    provider: str
    eligible: bool
    rejected: tuple[Rejection, ...] = ()
    estimated_cost_usd: Decimal | None = None  # expected; None = price not known
    maximum_cost_usd: Decimal | None = None  # upper bound, used for limits and reservations
    scores: dict[str, float] = Field(default_factory=dict)
    total: float | None = None


class RoutingDecision(_Frozen):
    selected_model_id: str | None
    selected_provider: str | None
    reason: str
    candidates: tuple[Candidate, ...]

    @property
    def selected(self) -> Candidate | None:
        return next((c for c in self.candidates if c.model_id == self.selected_model_id), None)

    @property
    def blocked_by_budget(self) -> bool:
        """Some model would have been usable if not for the budget."""
        return self.selected_model_id is None and any(
            c.rejected and set(c.rejected) <= BUDGET_REJECTIONS for c in self.candidates
        )
