import uuid
from datetime import datetime
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.models.task import RunStatus, TaskStatus

TaskInput = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=8_000)]


class TaskCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    input: TaskInput
    agent_id: uuid.UUID | None = None
    follow_up_of: uuid.UUID | None = None


class PersonRef(BaseModel):
    id: uuid.UUID
    full_name: str


class TaskOut(BaseModel):
    id: uuid.UUID
    conversation_id: uuid.UUID
    follow_up_of_id: uuid.UUID | None
    title: str
    input: str
    status: TaskStatus
    result: str | None
    error_code: str | None
    error_message: str | None
    agent_id: uuid.UUID | None
    agent_name: str | None
    created_by: PersonRef | None
    input_tokens: int
    output_tokens: int
    cancel_requested: bool
    workflow_run_id: uuid.UUID | None = None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class TaskPage(BaseModel):
    items: list[TaskOut]
    next_cursor: str | None


class RunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    task_id: uuid.UUID
    parent_run_id: uuid.UUID | None
    agent_id: uuid.UUID | None
    agent_name: str
    agent_version: int
    depth: int
    status: RunStatus
    model_id: str
    input: str
    output: str | None
    stop_reason: str | None
    steps: int
    input_tokens: int
    output_tokens: int
    cache_read_input_tokens: int
    cache_creation_input_tokens: int
    error_code: str | None
    error_message: str | None
    started_at: datetime
    finished_at: datetime | None


class ToolCallOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    run_id: uuid.UUID
    tool_name: str
    level: int | None
    decision: str
    status: str
    input: dict[str, Any]
    output: dict[str, Any] | None
    error: str | None
    started_at: datetime
    finished_at: datetime | None


class RunEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    seq: int
    run_id: uuid.UUID | None
    type: str
    message: str
    data: dict[str, Any]
    created_at: datetime


class TaskDetail(TaskOut):
    runs: list[RunOut]


class RunDetail(RunOut):
    tool_calls: list[ToolCallOut]


class ConversationOut(BaseModel):
    conversation_id: uuid.UUID
    title: str
    task_count: int
    last_status: TaskStatus
    last_activity_at: datetime


class TaskStats(BaseModel):
    queued: int
    running: int
    succeeded: int
    failed: int
    cancelled: int
