"""Model routing API schemas. Money is a decimal string in JSON, so it stays exact."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.intelligence.registry import REGISTRY
from app.intelligence.types import (
    MAX_ESCALATIONS_LIMIT,
    CostStatus,
    Optimization,
    PrivacyPolicy,
    RoutingMode,
    ScoringConfig,
    Trigger,
)

ProviderId = Literal["anthropic", "gemini"]
Usd = Annotated[Decimal, Field(gt=0, le=100_000, max_digits=12, decimal_places=6)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


def _known_models(ids: list[str]) -> list[str]:
    unknown = sorted(set(ids) - REGISTRY.keys())
    if unknown:
        raise ValueError(f"Unknown model: {', '.join(unknown)}.")
    return sorted(set(ids))


class PolicySettings(BaseModel):
    """Everything an admin can set. Budgets left out (null) mean "no limit"."""

    model_config = ConfigDict(extra="forbid")

    name: Name = "Organization policy"
    is_active: bool = True
    routing_mode: RoutingMode = "adaptive"
    optimization: Optimization = "balanced"
    enabled_providers: list[ProviderId] | None = None
    allowed_models: list[str] | None = None
    excluded_models: list[str] = Field(default_factory=list)
    monthly_budget_usd: Usd | None = None
    max_task_cost_usd: Usd | None = None
    max_attempt_cost_usd: Usd | None = None
    provider_budgets_usd: dict[ProviderId, Usd] = Field(default_factory=dict)
    escalation_enabled: bool = True
    max_escalations: int = Field(default=1, ge=0, le=MAX_ESCALATIONS_LIMIT)
    failover_enabled: bool = True
    min_quality_score: int = Field(default=0, ge=0, le=100)
    privacy_policy: PrivacyPolicy = "protect_sensitive"
    scoring: ScoringConfig = Field(default_factory=ScoringConfig)

    @model_validator(mode="after")
    def _usable(self) -> Self:
        if self.enabled_providers is not None:
            if not self.enabled_providers:
                raise ValueError("Turn on at least one provider.")
            self.enabled_providers = sorted(set(self.enabled_providers))
        self.excluded_models = _known_models(self.excluded_models)
        if self.allowed_models is not None:
            self.allowed_models = _known_models(self.allowed_models)
        usable = [
            m
            for m in REGISTRY.values()
            if (self.enabled_providers is None or m.provider in self.enabled_providers)
            and (self.allowed_models is None or m.id in self.allowed_models)
            and m.id not in self.excluded_models
            and m.quality >= self.min_quality_score
        ]
        if not usable:
            raise ValueError("This policy leaves no model to use.")
        return self


class PolicyCreate(PolicySettings):
    pass


class PolicyUpdate(BaseModel):
    """Only the settings sent are changed; the merged result is validated as a whole."""

    model_config = ConfigDict(extra="forbid")

    expected_version: int = Field(ge=1)
    changes: dict[str, Any] = Field(min_length=1)


class PolicyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    version: int
    is_active: bool
    routing_mode: RoutingMode
    optimization: Optimization
    enabled_providers: list[str] | None
    allowed_models: list[str] | None
    excluded_models: list[str]
    monthly_budget_usd: Decimal | None
    max_task_cost_usd: Decimal | None
    max_attempt_cost_usd: Decimal | None
    provider_budgets_usd: dict[str, Decimal]
    escalation_enabled: bool
    max_escalations: int
    failover_enabled: bool
    min_quality_score: int
    privacy_policy: PrivacyPolicy
    scoring: ScoringConfig
    created_at: datetime
    updated_at: datetime


class ProviderOut(BaseModel):
    id: str
    connected: bool
    billing_tier: Literal["free", "paid"]
    paused: bool  # the circuit is open after repeated failures


class BudgetOut(BaseModel):
    """This calendar month (UTC): list-price estimates, plus amounts held for running calls."""

    period_start: datetime
    period_end: datetime
    spent_usd: Decimal
    held_usd: Decimal  # calls running now, or whose real cost was never learned
    unknown_cost_calls: int
    limit_usd: Decimal | None
    by_provider: dict[str, Decimal]


class IntelligenceStatusOut(BaseModel):
    enabled: bool
    policy: PolicyOut | None  # None = built-in defaults
    providers: list[ProviderOut]
    budget: BudgetOut
    adaptive_agents: int
    fixed_agents: int
    max_escalations_limit: int


class PriceOut(BaseModel):
    effective_from: date
    input_usd_per_mtok: Decimal
    output_usd_per_mtok: Decimal
    source: str


class RegistryModelOut(BaseModel):
    id: str
    display_name: str
    provider: str
    available: bool
    unavailable_reason: str | None
    quality: int
    latency: Literal["fast", "medium", "slow"]
    context_window: int
    max_output_tokens: int
    efforts: list[str]
    function_calling: bool
    structured_output: bool
    vision: bool
    web_search: bool
    web_fetch: bool
    billing_tier: Literal["free", "paid"]
    price: PriceOut | None
    next_price: PriceOut | None
    deprecated: bool
    verified_on: date


class DecisionOut(BaseModel):
    id: uuid.UUID
    created_at: datetime
    task_id: uuid.UUID | None
    agent_name: str
    routing_mode: RoutingMode
    trigger: Trigger
    complexity_score: float
    complexity_class: str
    category: str
    selected_model_id: str | None
    selected_provider: str | None
    decision_reason: str
    estimated_cost_usd: Decimal | None
    attempts: int
    outcome: Literal["succeeded", "failed", "cancelled"] | None  # latest attempt


class DecisionPage(BaseModel):
    items: list[DecisionOut]
    next_before: datetime | None  # pass as ``before`` for the next page


class CandidateOut(BaseModel):
    model_id: str
    display_name: str
    provider: str
    eligible: bool
    reasons: list[str]
    estimated_cost_usd: Decimal | None
    maximum_cost_usd: Decimal | None
    scores: dict[str, float]
    total: float | None


class AttemptOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    model_id: str
    provider: str
    attempt_number: int
    status: str
    input_tokens: int | None
    output_tokens: int | None
    estimated_cost_usd: Decimal | None
    cost_status: CostStatus
    latency_ms: int
    failure_code: str | None
    evaluation_score: int | None
    evaluation_reason: str | None
    escalation_reason: str | None
    started_at: datetime
    completed_at: datetime


class DecisionDetailOut(DecisionOut):
    policy_version: int
    escalation_number: int
    analysis: dict[str, Any]
    candidates: list[CandidateOut]
    execution: list[AttemptOut]
    related: list[DecisionOut]  # every decision of the same agent run, oldest first


class ModelMetricsOut(BaseModel):
    model_id: str
    display_name: str
    provider: str
    attempts: int
    succeeded: int
    failed: int
    cancelled: int
    average_latency_ms: float | None
    evaluated: int
    evaluation_passed: int
    input_tokens: int
    output_tokens: int
    known_cost_usd: Decimal
    unknown_cost_calls: int


class MetricsOut(BaseModel):
    days: int
    since: datetime
    decisions: int
    adaptive_decisions: int
    rejected: int
    escalations: int
    failovers: int
    attempts: int
    succeeded: int
    known_cost_usd: Decimal
    unknown_cost_calls: int
    models: list[ModelMetricsOut]
    by_complexity: dict[str, dict[str, int]]  # class -> model -> decisions


class PreviewIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    input: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20_000)]
    agent_id: uuid.UUID | None = None


class PreviewOut(BaseModel):
    selected_model_id: str | None
    selected_provider: str | None
    reason: str
    analysis: dict[str, Any]
    candidates: list[CandidateOut]
    policy_version: int
