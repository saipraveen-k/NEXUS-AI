from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

ComponentStatus = Literal["ok", "error"]


class LivenessResponse(BaseModel):
    status: Literal["ok"] = "ok"
    service: str
    version: str
    environment: str
    timestamp: datetime


class ComponentHealth(BaseModel):
    name: str = Field(description="Dependency identifier: 'postgres', 'pgvector' or 'redis'.")
    status: ComponentStatus
    latency_ms: float | None = Field(default=None, ge=0)
    detail: str | None = Field(
        default=None,
        description="Human-readable detail. Never contains credentials or connection strings.",
    )
    version: str | None = None


class ReadinessResponse(BaseModel):
    status: Literal["ready", "not_ready"]
    checked_at: datetime
    components: list[ComponentHealth]
