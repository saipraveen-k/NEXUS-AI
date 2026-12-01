"""Provider-neutral interface. Agents depend on this, never on a vendor SDK directly."""

from dataclasses import dataclass, field
from typing import Literal, Protocol

from app.ai.catalog import Effort
from app.core.errors import AppError

StopReason = Literal["end_turn", "max_tokens", "refusal", "tool_use", "pause_turn", "other"]


@dataclass(frozen=True, slots=True)
class ChatMessage:
    role: Literal["user", "assistant"]
    content: str


@dataclass(frozen=True, slots=True)
class GenerationRequest:
    model_id: str
    system: str
    messages: list[ChatMessage]
    max_output_tokens: int
    effort: Effort
    temperature: float | None = None


@dataclass(frozen=True, slots=True)
class TokenUsage:
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_input_tokens: int = 0
    cache_creation_input_tokens: int = 0


@dataclass(frozen=True, slots=True)
class GenerationResult:
    text: str
    stop_reason: StopReason
    model_id: str  # the model that actually produced the answer (may be a fallback)
    usage: TokenUsage
    fallback_used: bool = False
    refusal_category: str | None = None
    provider_request_id: str | None = None
    warnings: list[str] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class ProviderStatus:
    provider: str
    configured: bool
    reachable: bool | None  # None = not checked
    detail: str


class ProviderNotConfiguredError(AppError):
    status_code = 503
    code = "provider_not_configured"


class ProviderError(AppError):
    """Upstream model provider failure, mapped to a safe client-facing message."""

    status_code = 502
    code = "provider_error"


class ModelProvider(Protocol):
    provider_id: str

    @property
    def configured(self) -> bool: ...

    async def generate(self, request: GenerationRequest) -> GenerationResult: ...

    async def check(self) -> ProviderStatus: ...

    async def aclose(self) -> None: ...
