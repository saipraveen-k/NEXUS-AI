import uuid
from datetime import datetime
from typing import Annotated, Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.models.task import TaskStatus
from app.models.workflow import WorkflowRunStatus, WorkflowStatus, WorkflowTrigger
from app.schemas.tasks import PersonRef

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
StepName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Instruction = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4_000)
]
ConditionValue = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]

MAX_STEPS = 10
MIN_INTERVAL_MINUTES = 15
MAX_INTERVAL_MINUTES = 7 * 24 * 60


class StepCondition(BaseModel):
    """Deterministic gate evaluated on the previous step's output.

    The check is a case-insensitive substring match: ``HOT`` also matches
    "not HOT" or "hotel". Instruct the previous step to answer with a fixed
    token when a condition depends on it.
    """

    model_config = ConfigDict(extra="forbid")

    kind: Literal["always", "previous_contains", "previous_not_contains"] = "always"
    value: ConditionValue | None = None

    @model_validator(mode="after")
    def _value_required(self) -> Self:
        if self.kind == "always":
            self.value = None
        elif not self.value:
            raise ValueError("A condition needs text to look for.")
        return self

    def passes(self, previous_output: str | None) -> bool:
        if self.kind == "always":
            return True
        assert self.value is not None  # noqa: S101 - enforced by the validator
        found = self.value.casefold() in (previous_output or "").casefold()
        return found if self.kind == "previous_contains" else not found

    def describe(self) -> str:
        if self.kind == "always":
            return "always"
        verb = "contained" if self.kind == "previous_contains" else "did not contain"
        return f'the previous output {verb} "{self.value}"'


class WorkflowStep(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: StepName
    agent_id: uuid.UUID
    instruction: Instruction
    condition: StepCondition = Field(default_factory=StepCondition)


Steps = Annotated[list[WorkflowStep], Field(min_length=1, max_length=MAX_STEPS)]
Interval = Annotated[int, Field(ge=MIN_INTERVAL_MINUTES, le=MAX_INTERVAL_MINUTES)]


INBOX_PROVIDERS = ("google_workspace", "microsoft_365")


class TriggerConfig(BaseModel):
    """What an inbox or Slack trigger watches. Messages are matched case-insensitively."""

    model_config = ConfigDict(extra="forbid")

    provider: Literal["google_workspace", "microsoft_365", "slack"]
    channel_id: Annotated[str, StringConstraints(pattern=r"^[CG][A-Z0-9]{2,20}$")] | None = Field(
        default=None, description="Slack channel id (the app must be in the channel)."
    )
    match: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] = Field(
        default="",
        description="Only messages whose sender, subject or text contains this. Empty = all.",
    )


def check_trigger(
    trigger: WorkflowTrigger | None, interval: int | None, config: TriggerConfig | None
) -> None:
    if trigger == WorkflowTrigger.SCHEDULE and interval is None:
        raise ValueError("Scheduled workflows need schedule_interval_minutes.")
    if trigger == WorkflowTrigger.INBOX and (
        config is None or config.provider not in INBOX_PROVIDERS
    ):
        raise ValueError(
            "Inbox triggers need trigger_config with google_workspace or microsoft_365."
        )
    if trigger == WorkflowTrigger.SLACK and (
        config is None or config.provider != "slack" or not config.channel_id
    ):
        raise ValueError("Slack triggers need trigger_config with provider slack and a channel_id.")


class WorkflowCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] = ""
    trigger_type: WorkflowTrigger = WorkflowTrigger.MANUAL
    schedule_interval_minutes: Interval | None = None
    trigger_config: TriggerConfig | None = None
    steps: Steps

    @model_validator(mode="after")
    def _trigger(self) -> Self:
        check_trigger(self.trigger_type, self.schedule_interval_minutes, self.trigger_config)
        if self.trigger_type != WorkflowTrigger.SCHEDULE:
            self.schedule_interval_minutes = None
        if self.trigger_type not in (WorkflowTrigger.INBOX, WorkflowTrigger.SLACK):
            self.trigger_config = None
        return self


class WorkflowUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name | None = None
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = (
        None
    )
    status: WorkflowStatus | None = None
    trigger_type: WorkflowTrigger | None = None
    schedule_interval_minutes: Interval | None = None
    trigger_config: TriggerConfig | None = None
    steps: Steps | None = None


class WorkflowOut(BaseModel):
    id: uuid.UUID
    name: str
    description: str
    status: WorkflowStatus
    trigger_type: WorkflowTrigger
    schedule_interval_minutes: int | None
    next_run_at: datetime | None
    has_hook: bool
    trigger_config: TriggerConfig | None = None
    # Inbound triggers: when the poller last checked, and why it couldn't (if it couldn't).
    last_polled_at: datetime | None = None
    poll_error: str | None = None
    steps: list[WorkflowStep]
    version: int
    created_by: PersonRef | None
    last_run_at: datetime | None
    last_run_status: WorkflowRunStatus | None
    created_at: datetime
    updated_at: datetime
    # Shown exactly once: when an event trigger is created or its token is rotated.
    hook_url: str | None = None


class WorkflowRunCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    payload: dict[str, Any] | None = None


class WorkflowRunStep(BaseModel):
    index: int
    name: str
    agent_id: uuid.UUID
    condition: str
    state: Literal["pending", "skipped"] | TaskStatus
    reason: str | None
    task_id: uuid.UUID | None
    result: str | None
    error_message: str | None


class WorkflowRunOut(BaseModel):
    id: uuid.UUID
    workflow_id: uuid.UUID
    workflow_name: str
    workflow_version: int
    trigger: WorkflowTrigger
    status: WorkflowRunStatus
    current_step: int
    step_count: int
    run_as: PersonRef | None
    result: str | None
    error_code: str | None
    error_message: str | None
    cancel_requested: bool
    created_at: datetime
    finished_at: datetime | None


class WorkflowRunDetail(WorkflowRunOut):
    trigger_payload: dict[str, Any] | None
    steps: list[WorkflowRunStep]


class HookAccepted(BaseModel):
    run_id: uuid.UUID
