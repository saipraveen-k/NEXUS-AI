"""Model routing: an organization's policy, and the history of what was chosen and spent.

Decisions and attempts are append-only for the application role (no UPDATE or DELETE grant).
A reservation changes state once its call finishes, through column-level grants.
"""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CreatedAtMixin, TimestampMixin, UUIDPrimaryKeyMixin

_USD = Numeric(12, 6)


class ModelRoutingPolicy(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "model_routing_policies"
    __table_args__ = (
        UniqueConstraint("organization_id", "name", name="uq_model_routing_policies_name"),
        Index(
            "uq_model_routing_policies_active",
            "organization_id",
            unique=True,
            postgresql_where=text("is_active"),
        ),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(80))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    routing_mode: Mapped[str] = mapped_column(String(10))
    optimization: Mapped[str] = mapped_column(String(10))
    # NULL means "no restriction".
    enabled_providers: Mapped[list[str] | None] = mapped_column(JSONB(none_as_null=True))
    allowed_models: Mapped[list[str] | None] = mapped_column(JSONB(none_as_null=True))
    excluded_models: Mapped[list[str]] = mapped_column(JSONB, default=list)
    monthly_budget_usd: Mapped[Decimal | None] = mapped_column(_USD)
    max_task_cost_usd: Mapped[Decimal | None] = mapped_column(_USD)
    max_attempt_cost_usd: Mapped[Decimal | None] = mapped_column(_USD)
    # {"anthropic": "5.00"}: amounts are strings so they stay exact.
    provider_budgets_usd: Mapped[dict[str, str]] = mapped_column(JSONB, default=dict)
    escalation_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    max_escalations: Mapped[int] = mapped_column(Integer, default=1)
    failover_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    min_quality_score: Mapped[int] = mapped_column(Integer, default=0)
    privacy_policy: Mapped[str] = mapped_column(String(30))
    scoring: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    updated_by_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )


class ModelRoutingDecision(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """Why a model was chosen. Holds scores and reason codes, never task text."""

    __tablename__ = "model_routing_decisions"
    __table_args__ = (
        Index("ix_model_routing_decisions_org_created", "organization_id", "created_at"),
        Index("ix_model_routing_decisions_task", "task_id"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE")
    )
    # Both NULL for an agent test run, which has no task.
    task_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"))
    agent_run_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("agent_runs.id", ondelete="CASCADE")
    )
    agent_name: Mapped[str] = mapped_column(String(80))
    policy_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("model_routing_policies.id", ondelete="SET NULL")
    )
    policy_version: Mapped[int] = mapped_column(Integer)  # 0 = built-in default
    routing_mode: Mapped[str] = mapped_column(String(10))
    trigger: Mapped[str] = mapped_column(String(20))
    complexity_score: Mapped[Decimal] = mapped_column(Numeric(4, 1))
    complexity_class: Mapped[str] = mapped_column(String(10))
    analysis: Mapped[dict[str, Any]] = mapped_column(JSONB)
    # NULL when no model was eligible.
    selected_model_id: Mapped[str | None] = mapped_column(String(80))
    selected_provider: Mapped[str | None] = mapped_column(String(40))
    candidate_models: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    decision_reason: Mapped[str] = mapped_column(String(500))
    estimated_cost_usd: Mapped[Decimal | None] = mapped_column(_USD)
    escalation_number: Mapped[int] = mapped_column(Integer, default=0)


class ModelExecutionAttempt(UUIDPrimaryKeyMixin, Base):
    """One call to a provider. Written once, when the call ends."""

    __tablename__ = "model_execution_attempts"
    __table_args__ = (
        UniqueConstraint(
            "routing_decision_id", "attempt_number", name="uq_model_execution_attempts_number"
        ),
        Index("ix_model_execution_attempts_org_started", "organization_id", "started_at"),
        Index("ix_model_execution_attempts_task", "task_id"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE")
    )
    routing_decision_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("model_routing_decisions.id", ondelete="CASCADE")
    )
    task_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"))
    model_id: Mapped[str] = mapped_column(String(80))
    provider: Mapped[str] = mapped_column(String(40))
    attempt_number: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20))
    # NULL when the provider didn't report usage.
    input_tokens: Mapped[int | None] = mapped_column(Integer)
    output_tokens: Mapped[int | None] = mapped_column(Integer)
    # NULL when unknown; see cost_status.
    estimated_cost_usd: Mapped[Decimal | None] = mapped_column(_USD)
    cost_status: Mapped[str] = mapped_column(String(20))
    latency_ms: Mapped[int] = mapped_column(Integer)
    failure_code: Mapped[str | None] = mapped_column(String(60))
    evaluation_score: Mapped[int | None] = mapped_column(Integer)
    evaluation_reason: Mapped[str | None] = mapped_column(String(60))
    # Why this attempt exists, when it follows an escalation or failover.
    escalation_reason: Mapped[str | None] = mapped_column(String(60))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ModelBudgetReservation(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """Money held before a call, then settled or released."""

    __tablename__ = "model_budget_reservations"
    __table_args__ = (
        Index("ix_model_budget_reservations_org_created", "organization_id", "created_at"),
        Index("ix_model_budget_reservations_task", "task_id"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE")
    )
    task_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"))
    routing_decision_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("model_routing_decisions.id", ondelete="CASCADE")
    )
    provider: Mapped[str] = mapped_column(String(40))
    model_id: Mapped[str] = mapped_column(String(80))
    # The most this call could cost. NULL = price unknown (only possible without a budget).
    reserved_usd: Mapped[Decimal | None] = mapped_column(_USD)
    status: Mapped[str] = mapped_column(String(20), default="reserved")
    # NULL while reserved, and when the real cost is unknown (the reserved amount then counts).
    actual_usd: Mapped[Decimal | None] = mapped_column(_USD)
    settled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
