import uuid
from datetime import datetime
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.models.governance import ApprovalStatus

Note = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]


class ApprovalOut(BaseModel):
    id: uuid.UUID
    task_id: uuid.UUID | None
    run_id: uuid.UUID | None
    agent_id: uuid.UUID | None
    agent_name: str
    requested_by: str | None
    tool_name: str
    level: int
    risk: str
    title: str
    context: str | None
    payload: dict[str, Any]
    payload_hash: str
    status: ApprovalStatus
    expires_at: datetime
    decided_by: str | None
    decided_at: datetime | None
    decision_note: str | None
    executed_at: datetime | None
    execution_result: dict[str, Any] | None
    execution_error: str | None
    created_at: datetime


class ApproveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    payload_hash: str = Field(
        min_length=64,
        max_length=64,
        pattern="^[0-9a-f]{64}$",
        description="SHA-256 of the payload the reviewer saw (from the approval record).",
    )
    note: Note | None = None


class RejectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    note: Note | None = None


class ApprovalCounts(BaseModel):
    pending: int
