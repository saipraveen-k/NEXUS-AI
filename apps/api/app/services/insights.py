"""Deterministic aggregates over execution records: agent performance and model usage.

All numbers are computed in SQL from recorded rows (agent_runs, usage_records);
nothing is estimated except cost, which is labelled as an estimate at list price.
"""

from datetime import UTC, date, datetime, timedelta

from pydantic import BaseModel
from sqlalchemy import Date, Float, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.catalog import estimate_cost_usd, get_model
from app.models.agent import UsageRecord
from app.models.task import AgentRun, RunStatus


class AgentPerformance(BaseModel):
    agent_name: str
    runs: int
    succeeded: int
    failed: int
    avg_duration_seconds: float | None
    avg_steps: float | None
    input_tokens: int
    output_tokens: int


class ActivityStats(BaseModel):
    days: int
    runs: int
    succeeded: int
    failed: int
    cancelled: int
    running: int
    success_rate: float | None
    avg_duration_seconds: float | None
    input_tokens: int
    output_tokens: int
    by_agent: list[AgentPerformance]


class UsageBucket(BaseModel):
    key: str
    input_tokens: int
    output_tokens: int
    cache_read_input_tokens: int
    cache_creation_input_tokens: int
    estimated_cost_usd: float


class UsageDay(BaseModel):
    date: date
    input_tokens: int
    output_tokens: int
    estimated_cost_usd: float


class UsageSummary(BaseModel):
    days: int
    since: datetime
    input_tokens: int
    output_tokens: int
    cache_read_input_tokens: int
    cache_creation_input_tokens: int
    estimated_cost_usd: float
    by_day: list[UsageDay]
    by_model: list[UsageBucket]
    by_source: list[UsageBucket]


def _since(days: int) -> datetime:
    return datetime.now(UTC) - timedelta(days=days)


async def activity_stats(session: AsyncSession, *, days: int) -> ActivityStats:
    since = _since(days)
    duration = func.extract("epoch", AgentRun.finished_at - AgentRun.started_at)
    totals = (
        await session.execute(
            select(
                func.count(),
                func.count().filter(AgentRun.status == RunStatus.SUCCEEDED),
                func.count().filter(AgentRun.status == RunStatus.FAILED),
                func.count().filter(AgentRun.status == RunStatus.CANCELLED),
                func.count().filter(AgentRun.status == RunStatus.RUNNING),
                func.avg(duration).filter(AgentRun.finished_at.is_not(None)),
                func.coalesce(func.sum(AgentRun.input_tokens), 0),
                func.coalesce(func.sum(AgentRun.output_tokens), 0),
            ).where(AgentRun.started_at >= since)
        )
    ).one()
    by_agent_rows = (
        await session.execute(
            select(
                AgentRun.agent_name,
                func.count(),
                func.count().filter(AgentRun.status == RunStatus.SUCCEEDED),
                func.count().filter(AgentRun.status == RunStatus.FAILED),
                func.avg(duration).filter(AgentRun.finished_at.is_not(None)),
                func.avg(cast(AgentRun.steps, Float)),
                func.coalesce(func.sum(AgentRun.input_tokens), 0),
                func.coalesce(func.sum(AgentRun.output_tokens), 0),
            )
            .where(AgentRun.started_at >= since)
            .group_by(AgentRun.agent_name)
            .order_by(func.count().desc())
        )
    ).all()
    runs, succeeded, failed, cancelled, running = (int(totals[i]) for i in range(5))
    finished = succeeded + failed
    return ActivityStats(
        days=days,
        runs=runs,
        succeeded=succeeded,
        failed=failed,
        cancelled=cancelled,
        running=running,
        success_rate=round(succeeded / finished, 4) if finished else None,
        avg_duration_seconds=round(float(totals[5]), 2) if totals[5] is not None else None,
        input_tokens=int(totals[6]),
        output_tokens=int(totals[7]),
        by_agent=[
            AgentPerformance(
                agent_name=row[0],
                runs=int(row[1]),
                succeeded=int(row[2]),
                failed=int(row[3]),
                avg_duration_seconds=round(float(row[4]), 2) if row[4] is not None else None,
                avg_steps=round(float(row[5]), 2) if row[5] is not None else None,
                input_tokens=int(row[6]),
                output_tokens=int(row[7]),
            )
            for row in by_agent_rows
        ],
    )


def _cost(model_id: str, input_tokens: int, output_tokens: int) -> float:
    model = get_model(model_id)
    return (
        estimate_cost_usd(model, input_tokens=input_tokens, output_tokens=output_tokens)
        if model
        else 0.0
    )


async def usage_summary(session: AsyncSession, *, days: int) -> UsageSummary:
    since = _since(days)
    sums = (
        func.coalesce(func.sum(UsageRecord.input_tokens), 0),
        func.coalesce(func.sum(UsageRecord.output_tokens), 0),
        func.coalesce(func.sum(UsageRecord.cache_read_input_tokens), 0),
        func.coalesce(func.sum(UsageRecord.cache_creation_input_tokens), 0),
    )
    by_model_day = (
        await session.execute(
            select(cast(UsageRecord.created_at, Date), UsageRecord.model_id, *sums)
            .where(UsageRecord.created_at >= since)
            .group_by(cast(UsageRecord.created_at, Date), UsageRecord.model_id)
        )
    ).all()
    by_source_model = (
        await session.execute(
            select(UsageRecord.source, UsageRecord.model_id, *sums)
            .where(UsageRecord.created_at >= since)
            .group_by(UsageRecord.source, UsageRecord.model_id)
        )
    ).all()

    days_map: dict[date, list[float]] = {}
    models: dict[str, list[float]] = {}
    for day, model_id, inp, out, cread, cwrite in by_model_day:
        cost = _cost(model_id, int(inp), int(out))
        d = days_map.setdefault(day, [0, 0, 0.0])
        d[0] += int(inp)
        d[1] += int(out)
        d[2] += cost
        m = models.setdefault(model_id, [0, 0, 0, 0, 0.0])
        m[0] += int(inp)
        m[1] += int(out)
        m[2] += int(cread)
        m[3] += int(cwrite)
        m[4] += cost
    sources: dict[str, list[float]] = {}
    for source, model_id, inp, out, cread, cwrite in by_source_model:
        s = sources.setdefault(source, [0, 0, 0, 0, 0.0])
        s[0] += int(inp)
        s[1] += int(out)
        s[2] += int(cread)
        s[3] += int(cwrite)
        s[4] += _cost(model_id, int(inp), int(out))

    def buckets(data: dict[str, list[float]]) -> list[UsageBucket]:
        return [
            UsageBucket(
                key=key,
                input_tokens=int(v[0]),
                output_tokens=int(v[1]),
                cache_read_input_tokens=int(v[2]),
                cache_creation_input_tokens=int(v[3]),
                estimated_cost_usd=round(v[4], 6),
            )
            for key, v in sorted(data.items(), key=lambda kv: -kv[1][4])
        ]

    # Every day in the window, including days without usage, so charts are honest.
    start = since.date()
    by_day = []
    for offset in range(days + 1):
        current = start + timedelta(days=offset)
        values = days_map.get(current, [0, 0, 0.0])
        by_day.append(
            UsageDay(
                date=current,
                input_tokens=int(values[0]),
                output_tokens=int(values[1]),
                estimated_cost_usd=round(values[2], 6),
            )
        )
    model_buckets = buckets(models)
    return UsageSummary(
        days=days,
        since=since,
        input_tokens=sum(b.input_tokens for b in model_buckets),
        output_tokens=sum(b.output_tokens for b in model_buckets),
        cache_read_input_tokens=sum(b.cache_read_input_tokens for b in model_buckets),
        cache_creation_input_tokens=sum(b.cache_creation_input_tokens for b in model_buckets),
        estimated_cost_usd=round(sum(b.estimated_cost_usd for b in model_buckets), 6),
        by_day=by_day,
        by_model=model_buckets,
        by_source=buckets(sources),
    )
