"""Operations Intelligence: measured health of tasks, approvals and workflows, plus backlog.

Everything is read from existing records through the caller's RLS-scoped session, so an
organization only ever sees its own operations. Nothing is written and nothing is estimated:
medians are SQL ``percentile_cont`` over recorded timestamps, and findings are fixed rules
over those measurements (see ``findings``), each carrying the evidence it was based on.
"""

from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import String, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.crm import Contact, Deal, DealStage
from app.models.finance import Invoice, InvoiceStatus
from app.models.governance import Approval, ApprovalStatus
from app.models.marketing import Content, ContentStatus
from app.models.task import Task, TaskStatus
from app.models.workflow import Workflow, WorkflowRun, WorkflowRunStatus, WorkflowTrigger
from app.schemas.operations import (
    ApprovalHealth,
    ApprovalToolStats,
    BacklogItem,
    ErrorCount,
    Finding,
    OperationsOverview,
    StepTiming,
    TaskHealth,
    WorkflowHealth,
)

# A scheduled run counts as late once it is this far past its due time (the worker polls
# every few seconds, so anything beyond this means it is not running or is overloaded).
SCHEDULE_GRACE = timedelta(minutes=10)
# Thresholds for the rule-based findings.
QUEUE_WAIT_WARNING_SECONDS = 15 * 60
APPROVAL_WAIT_WARNING_SECONDS = 24 * 3600
FAILURE_RATE_WARNING_BPS = 2_500
MIN_RUNS_FOR_RATE = 4
REPEATED_ERROR_COUNT = 3
# A step is a bottleneck when it takes at least this many times the next slowest step.
BOTTLENECK_FACTOR = 2
MIN_TASKS_FOR_BOTTLENECK = 3

_TASK_HREF = "/tasks"


def _seconds(value: Any) -> int | None:
    return None if value is None else max(0, round(float(value)))


def _rate(part: int, whole: int) -> int | None:
    return (part * 10_000) // whole if whole else None


def _median(expr: Any) -> Any:
    return func.percentile_cont(0.5).within_group(expr)


def _epoch(expr: Any) -> Any:
    return func.extract("epoch", expr)


async def _task_health(session: AsyncSession, since: datetime, now: datetime) -> TaskHealth:
    wait = _epoch(Task.started_at - Task.created_at)
    run = _epoch(Task.finished_at - Task.started_at)
    window = (
        await session.execute(
            select(
                func.count(),
                func.count().filter(Task.status == TaskStatus.SUCCEEDED),
                func.count().filter(Task.status == TaskStatus.FAILED),
                func.count().filter(Task.status == TaskStatus.CANCELLED),
                _median(wait).filter(Task.started_at.is_not(None)),
                _median(run).filter(Task.finished_at.is_not(None), Task.started_at.is_not(None)),
            ).where(Task.created_at >= since)
        )
    ).one()
    current = (
        await session.execute(
            select(
                func.count().filter(Task.status == TaskStatus.QUEUED),
                func.count().filter(Task.status == TaskStatus.RUNNING),
                func.count().filter(Task.status == TaskStatus.RUNNING, Task.lease_expires_at < now),
                func.min(Task.created_at).filter(Task.status == TaskStatus.QUEUED),
            ).where(Task.status.in_((TaskStatus.QUEUED, TaskStatus.RUNNING)))
        )
    ).one()
    errors = (
        await session.execute(
            select(Task.error_code, func.count())
            .where(
                Task.created_at >= since,
                Task.status == TaskStatus.FAILED,
                Task.error_code.is_not(None),
            )
            .group_by(Task.error_code)
            .order_by(func.count().desc(), Task.error_code)
            .limit(10)
        )
    ).all()
    succeeded, failed = int(window[1]), int(window[2])
    oldest = current[3]
    return TaskHealth(
        created=int(window[0]),
        succeeded=succeeded,
        failed=failed,
        cancelled=int(window[3]),
        queued=int(current[0]),
        running=int(current[1]),
        stalled=int(current[2]),
        oldest_queued_seconds=_seconds((now - oldest).total_seconds()) if oldest else None,
        success_rate_bps=_rate(succeeded, succeeded + failed),
        median_wait_seconds=_seconds(window[4]),
        median_run_seconds=_seconds(window[5]),
        failures_by_error=[ErrorCount(error_code=c, count=int(n)) for c, n in errors],
    )


async def _approval_health(session: AsyncSession, since: datetime, now: datetime) -> ApprovalHealth:
    decision = _epoch(Approval.decided_at - Approval.created_at)
    decided_in_window = (Approval.decided_at.is_not(None), Approval.decided_at >= since)
    pending = Approval.status == ApprovalStatus.PENDING
    row = (
        await session.execute(
            select(
                func.count().filter(pending),
                func.min(Approval.created_at).filter(pending),
                func.count().filter(pending, Approval.expires_at <= now + timedelta(hours=24)),
                func.count().filter(*decided_in_window),
                _median(decision).filter(*decided_in_window),
                func.count().filter(
                    Approval.status == ApprovalStatus.EXPIRED, Approval.expires_at >= since
                ),
            )
        )
    ).one()
    by_tool = (
        await session.execute(
            select(
                Approval.tool_name,
                func.count().filter(pending),
                func.count().filter(*decided_in_window),
                _median(decision).filter(*decided_in_window),
            )
            .where((Approval.created_at >= since) | pending)
            .group_by(Approval.tool_name)
            .order_by(func.count().desc(), Approval.tool_name)
        )
    ).all()
    oldest = row[1]
    return ApprovalHealth(
        pending=int(row[0]),
        oldest_pending_seconds=_seconds((now - oldest).total_seconds()) if oldest else None,
        expiring_within_24h=int(row[2]),
        decided=int(row[3]),
        median_decision_seconds=_seconds(row[4]),
        expired=int(row[5]),
        by_tool=[
            ApprovalToolStats(
                tool_name=name,
                pending=int(p),
                decided=int(d),
                median_decision_seconds=_seconds(m),
            )
            for name, p, d, m in by_tool
        ],
    )


async def _workflow_health(
    session: AsyncSession, since: datetime, now: datetime
) -> list[WorkflowHealth]:
    workflows = (await session.scalars(select(Workflow).order_by(Workflow.name))).all()
    if not workflows:
        return []
    duration = _epoch(WorkflowRun.finished_at - WorkflowRun.created_at)
    status = WorkflowRun.status
    stats = {
        row[0]: row[1:]
        for row in (
            await session.execute(
                select(
                    WorkflowRun.workflow_id,
                    func.count(),
                    func.count().filter(status == WorkflowRunStatus.SUCCEEDED),
                    func.count().filter(status == WorkflowRunStatus.FAILED),
                    func.count().filter(status == WorkflowRunStatus.CANCELLED),
                    func.count().filter(status == WorkflowRunStatus.RUNNING),
                    _median(duration).filter(WorkflowRun.finished_at.is_not(None)),
                )
                .where(WorkflowRun.created_at >= since)
                .group_by(WorkflowRun.workflow_id)
            )
        ).all()
    }
    ranked = select(
        WorkflowRun.workflow_id,
        WorkflowRun.created_at,
        WorkflowRun.status,
        func.row_number()
        .over(partition_by=WorkflowRun.workflow_id, order_by=WorkflowRun.created_at.desc())
        .label("rank"),
    ).subquery()
    last = {
        row[0]: (row[1], row[2])
        for row in (
            await session.execute(
                select(ranked.c.workflow_id, ranked.c.created_at, ranked.c.status).where(
                    ranked.c.rank == 1
                )
            )
        ).all()
    }
    top_errors: dict[Any, ErrorCount] = {}
    for wf_id, code, count in (
        await session.execute(
            select(WorkflowRun.workflow_id, WorkflowRun.error_code, func.count())
            .where(
                WorkflowRun.created_at >= since,
                WorkflowRun.status == WorkflowRunStatus.FAILED,
                WorkflowRun.error_code.is_not(None),
            )
            .group_by(WorkflowRun.workflow_id, WorkflowRun.error_code)
            .order_by(func.count().desc(), WorkflowRun.error_code)
        )
    ).all():
        top_errors.setdefault(wf_id, ErrorCount(error_code=code, count=int(count)))

    result = []
    for wf in workflows:
        runs, ok, failed, cancelled, running, median = stats.get(wf.id, (0, 0, 0, 0, 0, None))
        last_at, last_status = last.get(wf.id, (None, None))
        result.append(
            WorkflowHealth(
                id=wf.id,
                name=wf.name,
                status=wf.status,
                trigger_type=wf.trigger_type,
                schedule_interval_minutes=wf.schedule_interval_minutes,
                next_run_at=wf.next_run_at,
                schedule_late=(
                    wf.status.value == "active"
                    and wf.trigger_type == WorkflowTrigger.SCHEDULE
                    and wf.next_run_at is not None
                    and wf.next_run_at < now - SCHEDULE_GRACE
                ),
                runs=int(runs),
                succeeded=int(ok),
                failed=int(failed),
                cancelled=int(cancelled),
                running=int(running),
                success_rate_bps=_rate(int(ok), int(ok) + int(failed)),
                median_duration_seconds=_seconds(median),
                last_run_at=last_at,
                last_run_status=last_status,
                top_error=top_errors.get(wf.id),
            )
        )
    return result


async def _step_timings(session: AsyncSession, since: datetime) -> list[StepTiming]:
    step = Task.workflow_step
    name = func.jsonb_extract_path_text(WorkflowRun.steps, cast(step, String), "name")
    rows = (
        await session.execute(
            select(
                WorkflowRun.workflow_id,
                func.max(WorkflowRun.workflow_name),
                step,
                func.max(name),
                func.count(),
                func.count().filter(Task.status == TaskStatus.FAILED),
                _median(_epoch(Task.started_at - Task.created_at)).filter(
                    Task.started_at.is_not(None)
                ),
                _median(_epoch(Task.finished_at - Task.started_at)).filter(
                    Task.finished_at.is_not(None), Task.started_at.is_not(None)
                ),
            )
            .join(WorkflowRun, WorkflowRun.id == Task.workflow_run_id)
            .where(Task.created_at >= since, step.is_not(None))
            .group_by(WorkflowRun.workflow_id, step)
            .order_by(func.max(WorkflowRun.workflow_name), step)
        )
    ).all()
    return [
        StepTiming(
            workflow_id=wf_id,
            workflow_name=wf_name,
            step_index=int(index),
            step_name=step_name or f"Step {int(index) + 1}",
            tasks=int(tasks),
            failed=int(failed),
            median_wait_seconds=_seconds(wait),
            median_run_seconds=_seconds(run),
        )
        for wf_id, wf_name, index, step_name, tasks, failed, wait, run in rows
    ]


async def _backlog(
    session: AsyncSession, today: date, tasks: TaskHealth, approvals: ApprovalHealth, now: datetime
) -> list[BacklogItem]:
    async def count_oldest(stmt: Any) -> tuple[int, Any]:
        row = (await session.execute(stmt)).one()
        return int(row[0]), row[1]

    follow_ups = await count_oldest(
        select(func.count(), func.min(Contact.next_follow_up_on)).where(
            Contact.next_follow_up_on < today
        )
    )
    deals = await count_oldest(
        select(func.count(), func.min(Deal.expected_close_on)).where(
            Deal.stage.not_in((DealStage.WON, DealStage.LOST)), Deal.expected_close_on < today
        )
    )
    invoices = await count_oldest(
        select(func.count(), func.min(Invoice.due_date)).where(
            Invoice.status == InvoiceStatus.SENT, Invoice.due_date < today
        )
    )
    review = await count_oldest(
        select(func.count(), func.min(Content.updated_at)).where(
            Content.status == ContentStatus.IN_REVIEW
        )
    )

    def day(seconds: int | None) -> date | None:
        return None if seconds is None else (now - timedelta(seconds=seconds)).date()

    def as_date(value: Any) -> date | None:
        return value.date() if isinstance(value, datetime) else value

    return [
        BacklogItem(
            key="tasks_queued",
            label="Tasks waiting for a worker",
            count=tasks.queued,
            oldest=day(tasks.oldest_queued_seconds),
            href=_TASK_HREF,
        ),
        BacklogItem(
            key="approvals_pending",
            label="Approvals waiting for a decision",
            count=approvals.pending,
            oldest=day(approvals.oldest_pending_seconds),
            href="/approvals",
        ),
        BacklogItem(
            key="follow_ups_overdue",
            label="Contact follow-ups past their date",
            count=follow_ups[0],
            oldest=follow_ups[1],
            href="/intelligence/customers",
        ),
        BacklogItem(
            key="deals_past_close_date",
            label="Open deals past their expected close",
            count=deals[0],
            oldest=deals[1],
            href="/intelligence/sales",
        ),
        BacklogItem(
            key="invoices_overdue",
            label="Sent invoices past their due date",
            count=invoices[0],
            oldest=invoices[1],
            href="/intelligence/finance",
        ),
        BacklogItem(
            key="content_awaiting_review",
            label="Marketing content awaiting review",
            count=review[0],
            oldest=as_date(review[1]),
            href="/intelligence/marketing",
        ),
    ]


def _duration(seconds: int) -> str:
    if seconds < 90:
        return f"{seconds}s"
    if seconds < 90 * 60:
        return f"{round(seconds / 60)} min"
    if seconds < 48 * 3600:
        return f"{seconds / 3600:.1f} h"
    return f"{seconds / 86400:.1f} days"


def _pct(bps: int) -> str:
    return f"{bps // 100}.{bps % 100:02d}%"


def findings(
    *,
    tasks: TaskHealth,
    approvals: ApprovalHealth,
    workflows: Sequence[WorkflowHealth],
    steps: Sequence[StepTiming],
    backlog: Sequence[BacklogItem],
) -> list[Finding]:
    """Fixed rules over the measurements. Each finding states the numbers it rests on."""
    out: list[Finding] = []
    if tasks.stalled:
        out.append(
            Finding(
                severity="critical",
                code="tasks_stalled",
                title="Tasks stopped reporting progress",
                evidence=f"{tasks.stalled} running task(s) passed their worker lease without "
                "renewing it. The worker may have stopped.",
                href=_TASK_HREF,
            )
        )
    for wf in workflows:
        if wf.schedule_late and wf.next_run_at:
            out.append(
                Finding(
                    severity="critical",
                    code="schedule_late",
                    title=f"“{wf.name}” missed its scheduled run",
                    evidence=f"It was due at {wf.next_run_at.isoformat(timespec='minutes')} "
                    "and hasn't started. Scheduled runs need the worker to be running.",
                    href="/workflows",
                )
            )
    if tasks.oldest_queued_seconds is not None and (
        tasks.oldest_queued_seconds >= QUEUE_WAIT_WARNING_SECONDS
    ):
        out.append(
            Finding(
                severity="warning",
                code="queue_waiting",
                title="Tasks are waiting for a worker",
                evidence=f"{tasks.queued} queued; the oldest has waited "
                f"{_duration(tasks.oldest_queued_seconds)}.",
                href=_TASK_HREF,
            )
        )
    for wf in workflows:
        finished = wf.succeeded + wf.failed
        if (
            finished >= MIN_RUNS_FOR_RATE
            and wf.success_rate_bps is not None
            and 10_000 - wf.success_rate_bps >= FAILURE_RATE_WARNING_BPS
        ):
            common = (
                f" Most common error: {wf.top_error.error_code} ({wf.top_error.count})."
                if wf.top_error
                else ""
            )
            out.append(
                Finding(
                    severity="warning",
                    code="workflow_failures",
                    title=f"“{wf.name}” fails often",
                    evidence=f"{wf.failed} of {finished} finished runs failed "
                    f"({_pct(10_000 - wf.success_rate_bps)}).{common}",
                    href="/workflows",
                )
            )
    for err in tasks.failures_by_error:
        if err.count >= REPEATED_ERROR_COUNT:
            out.append(
                Finding(
                    severity="warning",
                    code="repeated_task_error",
                    title=f"Repeated task failure: {err.error_code}",
                    evidence=f"{err.count} tasks failed with {err.error_code} in this period.",
                    href=_TASK_HREF,
                )
            )
    if approvals.oldest_pending_seconds is not None and (
        approvals.oldest_pending_seconds >= APPROVAL_WAIT_WARNING_SECONDS
    ):
        out.append(
            Finding(
                severity="warning",
                code="approvals_waiting",
                title="Approvals are waiting more than a day",
                evidence=f"{approvals.pending} pending; the oldest has waited "
                f"{_duration(approvals.oldest_pending_seconds)}. "
                f"{approvals.expiring_within_24h} expire within 24 hours.",
                href="/approvals",
            )
        )
    if approvals.expired:
        out.append(
            Finding(
                severity="warning",
                code="approvals_expired",
                title="Approvals expired without a decision",
                evidence=f"{approvals.expired} approval request(s) expired in this period, so "
                "the work they were for didn't happen.",
                href="/approvals",
            )
        )
    by_workflow: dict[Any, list[StepTiming]] = {}
    for st in steps:
        by_workflow.setdefault(st.workflow_id, []).append(st)
    for group in by_workflow.values():
        timed = [
            (st, (st.median_wait_seconds or 0) + (st.median_run_seconds or 0))
            for st in group
            if st.tasks >= MIN_TASKS_FOR_BOTTLENECK and st.median_run_seconds is not None
        ]
        if len(timed) < 2:
            continue
        total = sum(t for _, t in timed)
        ranked = sorted(timed, key=lambda pair: pair[1], reverse=True)
        slowest, slowest_time = ranked[0]
        if total and slowest_time >= BOTTLENECK_FACTOR * ranked[1][1] and slowest_time > 0:
            out.append(
                Finding(
                    severity="info",
                    code="step_bottleneck",
                    title=f"“{slowest.step_name}” is the slowest step of “{slowest.workflow_name}”",
                    evidence=f"Median {_duration(slowest_time)} (waiting plus running) over "
                    f"{slowest.tasks} runs: {_pct(slowest_time * 10_000 // total)} of the "
                    "workflow's step time.",
                    href="/workflows",
                )
            )
    for item in backlog:
        if item.key in ("invoices_overdue", "follow_ups_overdue", "deals_past_close_date") and (
            item.count
        ):
            out.append(
                Finding(
                    severity="warning" if item.key == "invoices_overdue" else "info",
                    code=item.key,
                    title=item.label,
                    evidence=f"{item.count} open"
                    + (
                        f"; the oldest dates from {item.oldest.isoformat()}."
                        if item.oldest
                        else "."
                    ),
                    href=item.href,
                )
            )
    order = {"critical": 0, "warning": 1, "info": 2}
    return sorted(out, key=lambda f: order[f.severity])


async def overview(session: AsyncSession, *, days: int) -> OperationsOverview:
    now = datetime.now(UTC)
    since = now - timedelta(days=days)
    today = now.date()
    tasks = await _task_health(session, since, now)
    approvals = await _approval_health(session, since, now)
    workflows = await _workflow_health(session, since, now)
    steps = await _step_timings(session, since)
    backlog = await _backlog(session, today, tasks, approvals, now)
    return OperationsOverview(
        days=days,
        since=since,
        generated_at=now,
        today=today,
        tasks=tasks,
        approvals=approvals,
        workflows=workflows,
        steps=steps,
        backlog=backlog,
        findings=findings(
            tasks=tasks, approvals=approvals, workflows=workflows, steps=steps, backlog=backlog
        ),
    )


__all__ = ["findings", "overview"]
