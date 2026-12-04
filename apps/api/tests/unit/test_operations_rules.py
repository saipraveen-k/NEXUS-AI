"""Operations findings: fixed rules over measurements, each with its evidence."""

import uuid
from datetime import UTC, datetime
from typing import Any

from app.models.workflow import WorkflowRunStatus, WorkflowStatus, WorkflowTrigger
from app.schemas.operations import (
    ApprovalHealth,
    BacklogItem,
    ErrorCount,
    StepTiming,
    TaskHealth,
    WorkflowHealth,
)
from app.services.operations import findings

WF = uuid.uuid4()


def _tasks(**extra: Any) -> TaskHealth:
    base: dict[str, Any] = {
        "created": 0,
        "succeeded": 0,
        "failed": 0,
        "cancelled": 0,
        "queued": 0,
        "running": 0,
        "stalled": 0,
        "oldest_queued_seconds": None,
        "success_rate_bps": None,
        "median_wait_seconds": None,
        "median_run_seconds": None,
        "failures_by_error": [],
    }
    return TaskHealth(**{**base, **extra})


def _approvals(**extra: Any) -> ApprovalHealth:
    base: dict[str, Any] = {
        "pending": 0,
        "oldest_pending_seconds": None,
        "expiring_within_24h": 0,
        "decided": 0,
        "median_decision_seconds": None,
        "expired": 0,
        "by_tool": [],
    }
    return ApprovalHealth(**{**base, **extra})


def _workflow(succeeded: int, failed: int, **extra: Any) -> WorkflowHealth:
    finished = succeeded + failed
    base: dict[str, Any] = {
        "id": WF,
        "name": "Daily report",
        "status": WorkflowStatus.ACTIVE,
        "trigger_type": WorkflowTrigger.MANUAL,
        "schedule_interval_minutes": None,
        "next_run_at": None,
        "schedule_late": False,
        "runs": finished,
        "succeeded": succeeded,
        "failed": failed,
        "cancelled": 0,
        "running": 0,
        "success_rate_bps": (succeeded * 10_000) // finished if finished else None,
        "median_duration_seconds": None,
        "last_run_at": None,
        "last_run_status": WorkflowRunStatus.FAILED if failed else None,
        "top_error": ErrorCount(error_code="step_failed", count=failed) if failed else None,
    }
    return WorkflowHealth(**{**base, **extra})


def _step(index: int, wait: int, run: int, tasks: int = 5) -> StepTiming:
    return StepTiming(
        workflow_id=WF,
        workflow_name="Daily report",
        step_index=index,
        step_name=f"Step {index + 1}",
        tasks=tasks,
        failed=0,
        median_wait_seconds=wait,
        median_run_seconds=run,
    )


def _codes(**parts: Any) -> list[str]:
    args: dict[str, Any] = {
        "tasks": _tasks(),
        "approvals": _approvals(),
        "workflows": [],
        "steps": [],
        "backlog": [],
        **parts,
    }
    return [f.code for f in findings(**args)]


def test_nothing_to_report_when_everything_is_quiet() -> None:
    assert _codes() == []


def test_failure_rate_needs_enough_runs_and_a_high_rate() -> None:
    assert _codes(workflows=[_workflow(1, 2)]) == []  # only 3 finished runs
    assert _codes(workflows=[_workflow(4, 1)]) == []  # 20% < 25%
    result = findings(
        tasks=_tasks(),
        approvals=_approvals(),
        workflows=[_workflow(3, 1)],  # exactly 25%
        steps=[],
        backlog=[],
    )
    assert [f.code for f in result] == ["workflow_failures"]
    assert result[0].evidence == (
        "1 of 4 finished runs failed (25.00%). Most common error: step_failed (1)."
    )


def test_bottleneck_needs_a_dominant_step_with_enough_samples() -> None:
    assert _codes(steps=[_step(0, 10, 50), _step(1, 10, 50)]) == []  # 50/50 is not dominant
    assert _codes(steps=[_step(0, 0, 10), _step(1, 0, 600, tasks=2)]) == []  # too few samples
    result = findings(
        tasks=_tasks(),
        approvals=_approvals(),
        workflows=[],
        steps=[_step(0, 5, 25), _step(1, 30, 570)],
        backlog=[],
    )
    [bottleneck] = result
    assert bottleneck.code == "step_bottleneck"
    assert "Step 2" in bottleneck.title
    # 600 of 630 seconds of median step time.
    assert "Median 10 min" in bottleneck.evidence
    assert "95.23%" in bottleneck.evidence


def test_critical_findings_come_first() -> None:
    late = _workflow(
        0,
        0,
        trigger_type=WorkflowTrigger.SCHEDULE,
        schedule_late=True,
        next_run_at=datetime(2026, 12, 4, 9, 0, tzinfo=UTC),
    )
    codes = _codes(
        tasks=_tasks(
            stalled=1,
            queued=2,
            oldest_queued_seconds=3_600,
            failures_by_error=[ErrorCount(error_code="provider_error", count=3)],
        ),
        approvals=_approvals(pending=1, oldest_pending_seconds=90_000, expired=2),
        workflows=[late],
        backlog=[
            BacklogItem(
                key="invoices_overdue",
                label="Sent invoices past their due date",
                count=1,
                oldest=None,
                href="/intelligence/finance",
            ),
            BacklogItem(
                key="content_awaiting_review",
                label="Marketing content awaiting review",
                count=4,
                oldest=None,
                href="/intelligence/marketing",
            ),
        ],
    )
    assert codes[:2] == ["tasks_stalled", "schedule_late"]
    assert set(codes[2:]) == {
        "queue_waiting",
        "repeated_task_error",
        "approvals_waiting",
        "approvals_expired",
        "invoices_overdue",
    }
    # Below the thresholds nothing is reported.
    assert (
        _codes(
            tasks=_tasks(
                queued=1,
                oldest_queued_seconds=899,
                failures_by_error=[ErrorCount(error_code="x", count=2)],
            ),
            approvals=_approvals(pending=1, oldest_pending_seconds=86_399),
        )
        == []
    )
