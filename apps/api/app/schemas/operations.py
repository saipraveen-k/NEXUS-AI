"""Operations Intelligence: health of tasks, approvals and workflows, and open backlog.

Every number is measured from records NEXUS already keeps. Durations are whole seconds;
rates are basis points (10000 = 100%). ``None`` means there was nothing to measure.
"""

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel

from app.models.workflow import WorkflowRunStatus, WorkflowStatus, WorkflowTrigger


class ErrorCount(BaseModel):
    error_code: str
    count: int


class TaskHealth(BaseModel):
    created: int
    succeeded: int
    failed: int
    cancelled: int
    # Current state, not limited to the window.
    queued: int
    running: int
    stalled: int
    oldest_queued_seconds: int | None
    success_rate_bps: int | None
    median_wait_seconds: int | None
    median_run_seconds: int | None
    failures_by_error: list[ErrorCount]


class ApprovalToolStats(BaseModel):
    tool_name: str
    pending: int
    decided: int
    median_decision_seconds: int | None


class ApprovalHealth(BaseModel):
    pending: int
    oldest_pending_seconds: int | None
    expiring_within_24h: int
    decided: int
    median_decision_seconds: int | None
    expired: int
    by_tool: list[ApprovalToolStats]


class WorkflowHealth(BaseModel):
    id: uuid.UUID
    name: str
    status: WorkflowStatus
    trigger_type: WorkflowTrigger
    schedule_interval_minutes: int | None
    next_run_at: datetime | None
    schedule_late: bool
    runs: int
    succeeded: int
    failed: int
    cancelled: int
    running: int
    success_rate_bps: int | None
    median_duration_seconds: int | None
    last_run_at: datetime | None
    last_run_status: WorkflowRunStatus | None
    top_error: ErrorCount | None


class StepTiming(BaseModel):
    workflow_id: uuid.UUID
    workflow_name: str
    step_index: int
    step_name: str
    tasks: int
    failed: int
    median_wait_seconds: int | None
    median_run_seconds: int | None


class BacklogItem(BaseModel):
    key: Literal[
        "tasks_queued",
        "approvals_pending",
        "follow_ups_overdue",
        "deals_past_close_date",
        "invoices_overdue",
        "content_awaiting_review",
    ]
    label: str
    count: int
    oldest: date | None
    href: str


class Finding(BaseModel):
    """A rule-based observation from the records above, with its evidence. Not an AI guess."""

    severity: Literal["critical", "warning", "info"]
    code: str
    title: str
    evidence: str
    href: str | None


class OperationsOverview(BaseModel):
    days: int
    since: datetime
    generated_at: datetime
    today: date
    tasks: TaskHealth
    approvals: ApprovalHealth
    workflows: list[WorkflowHealth]
    steps: list[StepTiming]
    backlog: list[BacklogItem]
    findings: list[Finding]


__all__ = [
    "ApprovalHealth",
    "ApprovalToolStats",
    "BacklogItem",
    "ErrorCount",
    "Finding",
    "OperationsOverview",
    "StepTiming",
    "TaskHealth",
    "WorkflowHealth",
]
