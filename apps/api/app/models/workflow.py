"""Workflows (saved multi-step procedures) and their runs."""

import enum
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.task import _pg_enum


class WorkflowStatus(enum.StrEnum):
    ACTIVE = "active"
    PAUSED = "paused"


class WorkflowTrigger(enum.StrEnum):
    MANUAL = "manual"
    SCHEDULE = "schedule"
    EVENT = "event"
    INBOX = "inbox"  # new email in the connected Gmail or Outlook inbox
    SLACK = "slack"  # new message in a Slack channel


class WorkflowRunStatus(enum.StrEnum):
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


trigger_enum = _pg_enum(WorkflowTrigger, "workflow_trigger")


class Workflow(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A named sequence of agent steps. ``steps`` is validated by ``WorkflowStepIn``."""

    __tablename__ = "workflows"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(String(500), default="")
    status: Mapped[WorkflowStatus] = mapped_column(_pg_enum(WorkflowStatus, "workflow_status"))
    trigger_type: Mapped[WorkflowTrigger] = mapped_column(trigger_enum)
    schedule_interval_minutes: Mapped[int | None] = mapped_column(Integer)
    next_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    hook_token_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    # Inbound triggers: what to watch, the newest item handled, and the poller's state.
    trigger_config: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    trigger_cursor: Mapped[str | None] = mapped_column(String(64))
    last_polled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    poll_error: Mapped[str | None] = mapped_column(String(300))
    steps: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    updated_by_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )


class WorkflowRun(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One execution of a workflow. ``steps`` is a snapshot taken when the run started,
    so editing the workflow never changes a run in progress."""

    __tablename__ = "workflow_runs"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE")
    )
    workflow_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workflows.id", ondelete="CASCADE"))
    workflow_name: Mapped[str] = mapped_column(String(120))
    workflow_version: Mapped[int] = mapped_column(Integer)
    trigger: Mapped[WorkflowTrigger] = mapped_column(trigger_enum)
    status: Mapped[WorkflowRunStatus] = mapped_column(
        _pg_enum(WorkflowRunStatus, "workflow_run_status")
    )
    steps: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    current_step: Mapped[int] = mapped_column(Integer, default=-1)
    # One entry per step reached: {"index", "task_id" | None, "skipped", "reason"}.
    step_results: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)
    trigger_payload: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    run_as_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    started_by_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    result: Mapped[str | None] = mapped_column(Text)
    error_code: Mapped[str | None] = mapped_column(String(60))
    error_message: Mapped[str | None] = mapped_column(String(500))
    cancel_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
