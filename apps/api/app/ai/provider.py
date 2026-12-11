"""Provider-neutral interface. Agents depend on this, never on a vendor SDK directly.

Conversation messages use the Anthropic Messages content-block format as the
canonical internal shape (``{"role": ..., "content": str | list[block]}``);
another provider adapter would translate to and from it.
"""

from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

from app.ai.catalog import Effort
from app.core.errors import AppError

StopReason = Literal["end_turn", "max_tokens", "refusal", "tool_use", "pause_turn", "other"]
Message = dict[str, Any]


def user_text(text: str) -> Message:
    return {"role": "user", "content": text}


@dataclass(frozen=True, slots=True)
class GenerationRequest:
    model_id: str
    system: str
    messages: list[Message]
    max_output_tokens: int
    effort: Effort
    temperature: float | None = None
    tools: list[dict[str, Any]] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class TokenUsage:
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_input_tokens: int = 0
    cache_creation_input_tokens: int = 0

    @property
    def total(self) -> int:
        return (
            self.input_tokens
            + self.output_tokens
            + self.cache_read_input_tokens
            + self.cache_creation_input_tokens
        )

    def __add__(self, other: "TokenUsage") -> "TokenUsage":
        return TokenUsage(
            self.input_tokens + other.input_tokens,
            self.output_tokens + other.output_tokens,
            self.cache_read_input_tokens + other.cache_read_input_tokens,
            self.cache_creation_input_tokens + other.cache_creation_input_tokens,
        )


@dataclass(frozen=True, slots=True)
class ToolUse:
    id: str
    name: str
    input: dict[str, Any]


@dataclass(frozen=True, slots=True)
class ServerToolUse:
    """A tool the provider executed itself (e.g. web search), recorded for the timeline."""

    name: str
    input: dict[str, Any]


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
    tool_uses: list[ToolUse] = field(default_factory=list)
    server_tool_uses: list[ServerToolUse] = field(default_factory=list)
    # Opaque assistant content to append to the conversation unchanged (thinking, server-tool
    # and fallback blocks included). Only the provider that produced it interprets it.
    content: list[Any] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class ProviderStatus:
    provider: str
    configured: bool
    reachable: bool | None  # None = not checked
    detail: str


NO_PROVIDER_MESSAGE = (
    "No AI provider is connected. Set GEMINI_API_KEY (Google, free tier available) or "
    "ANTHROPIC_API_KEY (Claude) on the API server and worker, then restart them."
)


class ProviderNotConfiguredError(AppError):
    status_code = 503
    code = "provider_not_configured"


class ProviderError(AppError):
    """Upstream model provider failure, mapped to a safe client-facing message."""

    status_code = 502
    code = "provider_error"

    def __init__(
        self,
        message: str,
        *,
        details: Any = None,
        code: str | None = None,
        upstream_status: int | None = None,
    ) -> None:
        super().__init__(message, details=details, code=code)
        # The provider's own HTTP status, so failures can be told apart. Not sent to clients.
        self.upstream_status = upstream_status


class ModelProvider(Protocol):
    provider_id: str

    @property
    def configured(self) -> bool: ...

    async def generate(self, request: GenerationRequest) -> GenerationResult: ...

    async def check(self) -> ProviderStatus: ...

    async def aclose(self) -> None: ...
