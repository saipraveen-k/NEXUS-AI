import uuid
from datetime import datetime
from typing import Annotated, Any, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.agents.templates import AGENT_ICONS, AgentType
from app.ai.catalog import Effort, get_model
from app.models.agent import AgentStatus
from app.tools.builtin import TOOLS

AgentName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)]
Instructions = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=20, max_length=20_000)
]


class AgentLimits(BaseModel):
    model_config = ConfigDict(extra="forbid")

    max_steps: int = Field(default=10, ge=1, le=50, description="Model turns per run.")
    timeout_seconds: int = Field(default=180, ge=10, le=900)
    max_output_tokens: int = Field(default=8_000, ge=256, le=64_000, description="Per model turn.")
    token_budget: int = Field(
        default=200_000, ge=1_000, le=2_000_000, description="Total tokens per run."
    )


class AgentConfig(BaseModel):
    """A complete, validated agent configuration (becomes one immutable version)."""

    model_config = ConfigDict(extra="forbid")

    instructions: Instructions
    model_id: str
    effort: Effort
    temperature: float | None = Field(default=None, ge=0, le=1)
    tools: list[str] = Field(default_factory=list, max_length=30)
    limits: AgentLimits = Field(default_factory=AgentLimits)
    # Callers that don't mention routing keep the model they chose.
    routing_mode: Literal["adaptive", "fixed"] = "fixed"

    @field_validator("tools")
    @classmethod
    def _known_tools(cls, value: list[str]) -> list[str]:
        unknown = sorted(set(value) - TOOLS.names())
        if unknown:
            raise ValueError(f"Unknown tools: {', '.join(unknown)}")
        return sorted(set(value))

    @model_validator(mode="after")
    def _matches_model_capabilities(self) -> Self:
        model = get_model(self.model_id)
        if model is None:
            raise ValueError(f"Model {self.model_id!r} is not available.")
        if self.effort not in model.efforts:
            raise ValueError(f"{model.display_name} does not support effort {self.effort!r}.")
        if self.temperature is not None and not model.supports_temperature:
            raise ValueError(f"{model.display_name} does not support temperature.")
        if self.limits.max_output_tokens > model.max_output_tokens:
            raise ValueError(
                f"{model.display_name} allows at most {model.max_output_tokens} tokens."
            )
        provider_only = [
            name
            for name in self.tools
            if (tool := TOOLS.get(name)) is not None
            and tool.kind == "server"
            and model.provider != "anthropic"
        ]
        if provider_only:
            raise ValueError(
                f"{', '.join(provider_only)} run on Claude's servers and only work with Claude "
                f"models. Remove them to use {model.display_name}."
            )
        return self


class AgentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: AgentName
    description: Description = ""
    icon: str = "bot"
    agent_type: AgentType = AgentType.CUSTOM
    config: AgentConfig

    @field_validator("icon")
    @classmethod
    def _known_icon(cls, value: str) -> str:
        if value not in AGENT_ICONS:
            raise ValueError("Unknown icon.")
        return value


class AgentFromTemplate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    agent_type: AgentType
    name: AgentName | None = None


class AgentUpdate(BaseModel):
    """Metadata changes. Behaviour changes go through a new version."""

    model_config = ConfigDict(extra="forbid")

    name: AgentName | None = None
    description: Description | None = None
    icon: str | None = None
    status: AgentStatus | None = None

    @field_validator("icon")
    @classmethod
    def _known_icon(cls, value: str | None) -> str | None:
        if value is not None and value not in AGENT_ICONS:
            raise ValueError("Unknown icon.")
        return value


class AgentVersionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    config: AgentConfig
    change_note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] | None = (
        None
    )


class AgentVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    version: int
    instructions: str
    model_provider: str
    model_id: str
    effort: str
    temperature: float | None
    tools: list[str]
    limits: dict[str, Any]
    routing_mode: Literal["adaptive", "fixed"]
    change_note: str | None
    created_at: datetime
    created_by_id: uuid.UUID | None


class AgentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str
    icon: str
    agent_type: AgentType
    status: AgentStatus
    current_version: int
    created_at: datetime
    updated_at: datetime


class AgentDetail(AgentOut):
    config: AgentVersionOut


class AgentSummary(AgentOut):
    model_id: str
    effort: str
    tool_count: int
    routing_mode: Literal["adaptive", "fixed"]


class AgentTemplateOut(BaseModel):
    agent_type: AgentType
    name: str
    description: str
    icon: str
    responsibilities: list[str]
    instructions: str
    tools: list[str]
    model_id: str
    effort: str
    notes: list[str]


class ModelOut(BaseModel):
    id: str
    provider: str
    display_name: str
    description: str
    context_window: int
    max_output_tokens: int
    efforts: list[str]
    default_effort: str
    supports_temperature: bool
    input_usd_per_mtok: float
    output_usd_per_mtok: float


class ToolOut(BaseModel):
    name: str
    title: str
    description: str
    category: str
    level: int
    kind: str


class ProviderStatusOut(BaseModel):
    provider: str
    configured: bool
    reachable: bool | None
    detail: str
    checked_at: datetime | None


class AiCatalogOut(BaseModel):
    provider: ProviderStatusOut  # summary across providers
    providers: list[ProviderStatusOut]  # one per supported provider
    models: list[ModelOut]
    tools: list[ToolOut]
    templates: list[AgentTemplateOut]


class AgentTestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    input: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=8_000)]


class UsageOut(BaseModel):
    input_tokens: int
    output_tokens: int
    cache_read_input_tokens: int
    cache_creation_input_tokens: int


class AgentTestResult(BaseModel):
    output: str
    stop_reason: str
    agent_version: int
    requested_model_id: str
    model_id: str
    fallback_used: bool
    refusal_category: str | None
    usage: UsageOut
    estimated_cost_usd: float
    latency_ms: int
    warnings: list[str]
