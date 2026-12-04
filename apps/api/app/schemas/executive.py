"""Executive Intelligence: one view of exact figures from every module, rule-based risks,
and saved AI briefings tied to the facts they were written from."""

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.schemas.crm import MoneyTotal, PipelineSummary, ReferralSummary
from app.schemas.finance import CurrencySummary, Receivables
from app.schemas.marketing import MarketingOverview
from app.schemas.tasks import PersonRef


class WonDeals(BaseModel):
    """Deals marked won with a close time inside the period."""

    count: int
    unpriced: int
    totals: list[MoneyTotal]


class CustomerFacts(BaseModel):
    new_contacts: int  # contacts created in the period
    new_customers: int  # of those, contacts now at the customer stage
    customers_now: int


class OperationsHeadline(BaseModel):
    days: int
    tasks_succeeded: int
    tasks_failed: int
    success_rate_bps: int | None
    approvals_pending: int
    workflows_failing: int  # workflows whose last run failed
    critical_findings: int
    warning_findings: int


class Risk(BaseModel):
    severity: Literal["critical", "warning"]
    area: Literal["finance", "sales", "marketing", "operations"]
    code: str
    title: str
    evidence: str
    href: str | None


class ExecutiveOverview(BaseModel):
    """Exact figures. ``scopes`` says which period each section covers: some sections are
    measured over the chosen period, others are the current state."""

    start: date
    end: date
    today: date
    generated_at: datetime
    scopes: dict[str, str]
    finance: list[CurrencySummary]
    receivables: Receivables
    pipeline: PipelineSummary
    won: WonDeals
    referrals: ReferralSummary
    customers: CustomerFacts
    marketing: MarketingOverview
    operations: OperationsHeadline
    risks: list[Risk]


class ReportCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    start: date | None = None
    end: date | None = None
    agent_id: uuid.UUID | None = None


ReportStatus = Literal["queued", "running", "succeeded", "failed", "cancelled", "unavailable"]


class ReportOut(BaseModel):
    id: uuid.UUID
    period_start: date
    period_end: date
    facts_hash: str
    # False if the stored facts no longer match the hash taken when the report was made.
    facts_intact: bool
    task_id: uuid.UUID | None
    agent_name: str | None
    # From the linked task; "unavailable" when that task was deleted.
    status: ReportStatus
    # The agent's answer, verbatim. AI-written: it is not a source of figures.
    narrative: str | None
    error_message: str | None
    # Numbers in the narrative that do not appear in the fact sheet the agent was given.
    unverified_numbers: list[str]
    requested_by: PersonRef | None
    created_at: datetime


class ReportDetail(ReportOut):
    facts: ExecutiveOverview
    fact_sheet: str
