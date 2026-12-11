"""Background worker: claims queued tasks and executes them.

Run with:  python -m app.worker   (or `pnpm --filter @nexus/api worker`)

* Claiming uses ``FOR UPDATE SKIP LOCKED``, so any number of workers can run
  side by side without double-processing.
* A running task holds a lease that the worker renews. If a worker dies, the
  lease expires and the task is marked failed (``worker_lost``) rather than
  silently retried: agent work may have had effects, so retrying is the
  user's decision ("Retry" in the UI).
* It also runs workflows (``app.runtime.workflows``): starting due schedules and
  queuing each next step as a task.
* Claiming, lease handling and workflow bookkeeping are the worker's only
  RLS-bypassing operations; all task execution, and creating a workflow step's
  task, run in tenant sessions as the person the work acts for.
"""

import asyncio
import contextlib
import os
import signal
import socket
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import text, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.ai.provider import ModelProvider
from app.ai.router import build_model_provider
from app.core.config import Settings, get_settings
from app.core.logging import configure_logging, get_logger
from app.db.redis import create_redis
from app.db.session import create_engine, create_session_factory, system_session
from app.intelligence.failover import (
    CircuitBreaker,
    MemoryCircuitBreaker,
    RedisCircuitBreaker,
)
from app.models.governance import Approval, ApprovalStatus
from app.models.task import Task, TaskStatus
from app.runtime.executor import execute_task
from app.runtime.inbound import poll_inbound
from app.runtime.workflows import advance_runs, start_due_schedules
from app.services.sync_schedules import run_due_syncs
from app.tools.builtin import TOOLS
from app.tools.registry import ToolRegistry

logger = get_logger("nexus.worker")
WORKFLOW_TICK_SECONDS = 2.0


class Worker:
    def __init__(
        self,
        *,
        factory: async_sessionmaker[AsyncSession],
        provider: ModelProvider,
        registry: ToolRegistry = TOOLS,
        concurrency: int = 2,
        lease_seconds: int = 120,
        poll_interval: float = 1.0,
        worker_id: str | None = None,
        settings: Settings | None = None,
        breaker: CircuitBreaker | None = None,
    ) -> None:
        self.settings = settings
        self.breaker = breaker or MemoryCircuitBreaker()
        self.factory = factory
        self.provider = provider
        self.registry = registry
        self.concurrency = concurrency
        self.lease_seconds = lease_seconds
        self.poll_interval = poll_interval
        self.worker_id = worker_id or f"{socket.gethostname()}:{os.getpid()}:{uuid.uuid4().hex[:6]}"
        self._stopping = asyncio.Event()
        self._slots = asyncio.Semaphore(concurrency)
        self._running: set[asyncio.Task[None]] = set()

    def stop(self) -> None:
        self._stopping.set()

    async def claim(self) -> uuid.UUID | None:
        now = datetime.now(UTC)
        async with system_session(self.factory) as session:
            result = await session.execute(
                text(
                    """
                    UPDATE tasks SET status = 'running', started_at = :now, worker_id = :worker,
                           lease_expires_at = :lease, updated_at = :now
                    WHERE id = (
                        SELECT id FROM tasks
                        WHERE status = 'queued' AND cancel_requested_at IS NULL
                        ORDER BY created_at
                        FOR UPDATE SKIP LOCKED
                        LIMIT 1
                    )
                    RETURNING id
                    """
                ),
                {
                    "now": now,
                    "worker": self.worker_id,
                    "lease": now + timedelta(seconds=self.lease_seconds),
                },
            )
            task_id = result.scalar_one_or_none()
            await session.commit()
        return task_id

    async def reap_expired_leases(self) -> int:
        async with system_session(self.factory) as session:
            result = await session.execute(
                update(Task)
                .where(Task.status == TaskStatus.RUNNING, Task.lease_expires_at < datetime.now(UTC))
                .values(
                    status=TaskStatus.FAILED,
                    error_code="worker_lost",
                    error_message="The worker running this task stopped unexpectedly. Retry it.",
                    finished_at=datetime.now(UTC),
                    lease_expires_at=None,
                )
                .returning(Task.id)
            )
            reaped = list(result.scalars())
            await session.execute(
                update(Approval)
                .where(
                    Approval.status == ApprovalStatus.PENDING,
                    Approval.expires_at < datetime.now(UTC),
                )
                .values(status=ApprovalStatus.EXPIRED, updated_at=datetime.now(UTC))
            )
            await session.commit()
        if reaped:
            logger.warning("worker.leases_reaped", count=len(reaped))
        return len(reaped)

    async def _renew_lease(self, task_id: uuid.UUID) -> None:
        while True:
            await asyncio.sleep(self.lease_seconds / 3)
            async with system_session(self.factory) as session:
                await session.execute(
                    update(Task)
                    .where(Task.id == task_id, Task.status == TaskStatus.RUNNING)
                    .values(
                        lease_expires_at=datetime.now(UTC) + timedelta(seconds=self.lease_seconds)
                    )
                )
                await session.commit()

    async def run_task(self, task_id: uuid.UUID) -> TaskStatus:
        renewer = asyncio.create_task(self._renew_lease(task_id))
        try:
            status = await execute_task(
                task_id,
                factory=self.factory,
                provider=self.provider,
                registry=self.registry,
                settings=self.settings,
                breaker=self.breaker,
            )
        finally:
            renewer.cancel()
        logger.info("worker.task_finished", task_id=str(task_id), status=status.value)
        return status

    async def tick_workflows(self) -> dict[str, int]:
        """Start due scheduled and inbox/Slack runs, then move running workflow runs forward."""
        started = await start_due_schedules(self.factory)
        inbound = await poll_inbound(self.factory, self.settings) if self.settings else 0
        syncs = await run_due_syncs(self.factory, self.settings) if self.settings else {}
        outcomes = await advance_runs(
            self.factory,
            ai_configured=self.provider.configured,
            tasks_per_hour=self.settings.tasks_per_hour if self.settings else 60,
        )
        if started:
            outcomes["scheduled"] = started
        if inbound:
            outcomes["inbound"] = inbound
        for outcome, count in syncs.items():
            outcomes[f"sync_{outcome}"] = count
        return outcomes

    async def process_one(self) -> TaskStatus | None:
        """Claim and execute a single task (used by tests and one-shot runs)."""
        task_id = await self.claim()
        if task_id is None:
            return None
        return await self.run_task(task_id)

    async def run_forever(self) -> None:
        logger.info(
            "worker.started",
            worker_id=self.worker_id,
            concurrency=self.concurrency,
            ai_configured=self.provider.configured,
        )
        last_reap = 0.0
        last_workflows = 0.0
        loop = asyncio.get_running_loop()
        while not self._stopping.is_set():
            if loop.time() - last_reap > self.lease_seconds / 2:
                await self.reap_expired_leases()
                last_reap = loop.time()
            if loop.time() - last_workflows > WORKFLOW_TICK_SECONDS:
                try:
                    await self.tick_workflows()
                except Exception:
                    logger.exception("worker.workflow_tick_failed")
                last_workflows = loop.time()
            await self._slots.acquire()
            try:
                task_id = await self.claim()
            except Exception:
                self._slots.release()
                logger.exception("worker.claim_failed")
                await asyncio.sleep(self.poll_interval * 5)
                continue
            if task_id is None:
                self._slots.release()
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(self._stopping.wait(), timeout=self.poll_interval)
                continue
            job = asyncio.create_task(self._run_slot(task_id))
            self._running.add(job)
            job.add_done_callback(self._running.discard)
        if self._running:
            logger.info("worker.draining", in_flight=len(self._running))
            await asyncio.gather(*self._running, return_exceptions=True)
        logger.info("worker.stopped")

    async def _run_slot(self, task_id: uuid.UUID) -> None:
        try:
            await self.run_task(task_id)
        except Exception:
            logger.exception("worker.task_crashed", task_id=str(task_id))
        finally:
            self._slots.release()


async def _main(settings: Settings) -> None:
    engine = create_engine(settings.database_url)
    provider = build_model_provider(settings)
    redis = create_redis(settings.redis_url, timeout_seconds=settings.health_check_timeout_seconds)
    worker = Worker(
        factory=create_session_factory(engine),
        provider=provider,
        concurrency=settings.worker_concurrency,
        lease_seconds=settings.task_lease_seconds,
        poll_interval=settings.worker_poll_interval_seconds,
        settings=settings,
        breaker=RedisCircuitBreaker(redis),
    )
    loop = asyncio.get_running_loop()
    # Windows has no loop signal handlers; there, Ctrl+C raises KeyboardInterrupt instead.
    for sig in (signal.SIGINT, signal.SIGTERM):
        with contextlib.suppress(NotImplementedError):
            loop.add_signal_handler(sig, worker.stop)
    try:
        await worker.run_forever()
    finally:
        await provider.aclose()
        await redis.aclose()
        await engine.dispose()


def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level, json_output=settings.log_json)
    try:
        # Selector loop: psycopg async cannot run on Windows' Proactor loop.
        asyncio.run(_main(settings), loop_factory=asyncio.SelectorEventLoop)
    except KeyboardInterrupt:
        logger.info("worker.interrupted")


if __name__ == "__main__":
    main()
