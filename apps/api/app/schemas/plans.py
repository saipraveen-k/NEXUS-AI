from datetime import datetime

from pydantic import BaseModel

from app.core.plans import Plan


class PlanCounts(BaseModel):
    members: int
    agents: int
    workflows: int
    documents: int
    monthly_tokens: int


class PlanUsageOut(BaseModel):
    """The organization's plan, its limits and what is used now (counted, not estimated)."""

    plan: Plan
    label: str
    limits: PlanCounts
    used: PlanCounts
    period_start: datetime
    period_end: datetime
    # Online billing isn't connected; plans are changed by an operator.
    billing_connected: bool
