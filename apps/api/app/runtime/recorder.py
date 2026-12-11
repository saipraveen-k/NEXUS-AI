"""Persists the execution timeline: runs, tool calls and events.

Every write uses a tenant session acting as the task's creator, so RLS applies
to the worker exactly as it does to API requests. Each record is committed
immediately, which lets the UI follow progress live.
"""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.ai.catalog import get_model
from app.ai.provider import TokenUsage
from app.db.session import tenant_session
from app.models.agent import UsageRecord
from app.models.governance import Approval, ApprovalStatus
from app.models.task import AgentRun, RunEvent, RunStatus, ToolCall
from app.services.approvals import payload_hash


def _now() -> datetime:
    return datetime.now(UTC)


def _clip(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


class Recorder:
    def __init__(
        self,
        factory: async_sessionmaker[AsyncSession],
        *,
        task_id: uuid.UUID,
        organization_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> None:
        self._factory = factory
        self.task_id = task_id
        self.organization_id = organization_id
        self.user_id = user_id
        self._seq: int | None = None

    def session(self) -> Any:
        return tenant_session(
            self._factory, user_id=self.user_id, organization_id=self.organization_id
        )

    async def _next_seq(self, session: AsyncSession) -> int:
        if self._seq is None:
            current = await session.scalar(
                select(func.coalesce(func.max(RunEvent.seq), 0)).where(
                    RunEvent.task_id == self.task_id
                )
            )
            self._seq = int(current or 0)
        self._seq += 1
        return self._seq

    async def event(
        self,
        type_: str,
        message: str,
        *,
        run_id: uuid.UUID | None = None,
        data: dict[str, Any] | None = None,
    ) -> None:
        async with self.session() as session:
            session.add(
                RunEvent(
                    organization_id=self.organization_id,
                    task_id=self.task_id,
                    run_id=run_id,
                    seq=await self._next_seq(session),
                    type=type_,
                    message=_clip(message, 500),
                    data=data or {},
                )
            )
            await session.commit()

    async def start_run(
        self,
        *,
        agent_id: uuid.UUID,
        agent_name: str,
        agent_version: int,
        model_id: str,
        input_text: str,
        depth: int,
        parent_run_id: uuid.UUID | None,
    ) -> uuid.UUID:
        run = AgentRun(
            id=uuid.uuid4(),
            organization_id=self.organization_id,
            task_id=self.task_id,
            parent_run_id=parent_run_id,
            agent_id=agent_id,
            agent_name=agent_name,
            agent_version=agent_version,
            depth=depth,
            status=RunStatus.RUNNING,
            model_id=model_id,
            input=input_text,
            steps=0,
            input_tokens=0,
            output_tokens=0,
            cache_read_input_tokens=0,
            cache_creation_input_tokens=0,
            started_at=_now(),
        )
        async with self.session() as session:
            session.add(run)
            await session.commit()
        return run.id

    async def finish_run(
        self,
        run_id: uuid.UUID,
        *,
        status: RunStatus,
        steps: int,
        usage: TokenUsage,
        model_id: str,
        output: str | None = None,
        stop_reason: str | None = None,
        error_code: str | None = None,
        error_message: str | None = None,
        agent_id: uuid.UUID | None = None,
        agent_version: int | None = None,
        usage_by_model: dict[str, TokenUsage] | None = None,
    ) -> None:
        async with self.session() as session:
            await session.execute(
                update(AgentRun)
                .where(AgentRun.id == run_id)
                .values(
                    status=status,
                    model_id=model_id,
                    steps=steps,
                    output=output,
                    stop_reason=stop_reason,
                    error_code=error_code,
                    error_message=_clip(error_message, 500) if error_message else None,
                    input_tokens=usage.input_tokens,
                    output_tokens=usage.output_tokens,
                    cache_read_input_tokens=usage.cache_read_input_tokens,
                    cache_creation_input_tokens=usage.cache_creation_input_tokens,
                    finished_at=_now(),
                )
            )
            # One record per model, since a run may use more than one.
            for used_model, used in (usage_by_model or {model_id: usage}).items():
                if used.total == 0:
                    continue
                spec = get_model(used_model) or get_model(model_id)
                session.add(
                    UsageRecord(
                        organization_id=self.organization_id,
                        agent_id=agent_id,
                        agent_version=agent_version,
                        user_id=self.user_id,
                        source="agent_run",
                        provider=spec.provider if spec else "anthropic",
                        model_id=used_model,
                        input_tokens=used.input_tokens,
                        output_tokens=used.output_tokens,
                        cache_read_input_tokens=used.cache_read_input_tokens,
                        cache_creation_input_tokens=used.cache_creation_input_tokens,
                    )
                )
            await session.commit()

    async def tool_call(
        self,
        *,
        run_id: uuid.UUID,
        tool_name: str,
        level: int | None,
        decision: str,
        status: str,
        tool_input: dict[str, Any],
        output: dict[str, Any] | None = None,
        error: str | None = None,
        started_at: datetime,
    ) -> uuid.UUID:
        call = ToolCall(
            id=uuid.uuid4(),
            organization_id=self.organization_id,
            task_id=self.task_id,
            run_id=run_id,
            tool_name=tool_name,
            level=level,
            decision=decision,
            status=status,
            input=tool_input,
            output=output,
            error=_clip(error, 500) if error else None,
            started_at=started_at,
            finished_at=_now(),
        )
        async with self.session() as session:
            session.add(call)
            await session.commit()
        return call.id

    async def create_approval(
        self,
        *,
        run_id: uuid.UUID,
        agent_id: uuid.UUID,
        agent_name: str,
        tool_name: str,
        level: int,
        title: str,
        context: str | None,
        payload: dict[str, Any],
        ttl_hours: int,
    ) -> uuid.UUID:
        approval = Approval(
            id=uuid.uuid4(),
            organization_id=self.organization_id,
            task_id=self.task_id,
            run_id=run_id,
            requested_by_user_id=self.user_id,
            agent_id=agent_id,
            agent_name=agent_name,
            tool_name=tool_name,
            level=level,
            risk="high" if level >= 2 else "medium",
            title=_clip(title, 300),
            context=context,
            payload=payload,
            payload_hash=payload_hash(tool_name, payload),
            status=ApprovalStatus.PENDING,
            expires_at=_now() + timedelta(hours=ttl_hours),
        )
        async with self.session() as session:
            session.add(approval)
            await session.commit()
        return approval.id
