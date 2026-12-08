from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


class SyncScheduleIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool = True
    interval_hours: Annotated[int, Field(ge=6, le=168)] = 24
    # QuickBooks: each run imports from this many days back to today (re-imports are skipped).
    lookback_days: Annotated[int, Field(ge=1, le=90)] = 7


class SyncScheduleOut(BaseModel):
    provider: str
    enabled: bool
    interval_hours: int
    lookback_days: int
    next_run_at: datetime
    last_run_at: datetime | None
    last_error: str | None
    run_as: str | None  # full name of the admin the imports run as
