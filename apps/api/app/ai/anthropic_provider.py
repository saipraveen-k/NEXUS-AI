"""Anthropic Claude provider (official SDK, server-side credentials only).

Request policy:
* Reasoning depth is set with ``output_config.effort``. Current models reject
  ``temperature`` and thinking budgets, so those are only sent where the model
  catalog says they're supported.
* Server-side refusal fallbacks (``fallbacks="default"``) are enabled for models
  that support them: if the primary model declines, Anthropic re-runs the request
  on a fallback model in the same call. The result records which model answered.
* SDK errors are mapped to typed application errors with safe messages; the
  provider's raw error text is logged, never returned to clients.
"""

from typing import Any

import anthropic
from anthropic import AsyncAnthropic, transform_schema

from app.ai.catalog import DEFAULT_MODEL_ID, get_model
from app.ai.provider import (
    GenerationRequest,
    GenerationResult,
    ProviderError,
    ProviderNotConfiguredError,
    ProviderStatus,
    ServerToolUse,
    StopReason,
    TokenUsage,
    ToolUse,
)
from app.core.errors import RateLimitedError
from app.core.logging import get_logger

logger = get_logger("nexus.ai.anthropic")

FALLBACK_BETA = "server-side-fallback-2026-07-01"
_KNOWN_STOP_REASONS: set[str] = {"end_turn", "max_tokens", "refusal", "tool_use", "pause_turn"}
NOT_CONFIGURED_MESSAGE = (
    "Claude is not connected. Set ANTHROPIC_API_KEY on the API server and restart it."
)


def _strict_tool(tool: dict[str, Any]) -> dict[str, Any]:
    """Strict mode rejects limits such as ``maximum``; the SDK moves them into descriptions.

    The limits are still enforced: every tool input is validated before the tool runs.
    """
    if not tool.get("strict") or "input_schema" not in tool:
        return tool
    return {**tool, "input_schema": transform_schema(tool["input_schema"])}


class AnthropicProvider:
    provider_id = "anthropic"

    def __init__(self, client: AsyncAnthropic | None) -> None:
        self._client = client

    @classmethod
    def from_api_key(
        cls,
        api_key: str | None,
        *,
        timeout_seconds: float,
        base_url: str | None = None,
        http_client: Any = None,
    ) -> "AnthropicProvider":
        if not api_key:
            return cls(None)
        kwargs: dict[str, Any] = {"api_key": api_key, "timeout": timeout_seconds, "max_retries": 2}
        if base_url:
            kwargs["base_url"] = base_url
        if http_client is not None:
            kwargs["http_client"] = http_client
        return cls(AsyncAnthropic(**kwargs))

    @property
    def configured(self) -> bool:
        return self._client is not None

    def _require_client(self) -> AsyncAnthropic:
        if self._client is None:
            raise ProviderNotConfiguredError(NOT_CONFIGURED_MESSAGE)
        return self._client

    async def generate(self, request: GenerationRequest) -> GenerationResult:
        client = self._require_client()
        model = get_model(request.model_id)
        if model is None:
            raise ProviderError(
                f"Model {request.model_id!r} is not in the catalog.", code="bad_model"
            )

        params: dict[str, Any] = {
            "model": model.id,
            "max_tokens": request.max_output_tokens,
            "system": request.system,
            "messages": request.messages,
            "output_config": {"effort": request.effort},
        }
        if request.tools:
            params["tools"] = [_strict_tool(tool) for tool in request.tools]
        if model.supports_temperature and request.temperature is not None:
            params["temperature"] = request.temperature
        if model.supports_refusal_fallback:
            params["betas"] = [FALLBACK_BETA]
            params["fallbacks"] = "default"

        try:
            response = await client.beta.messages.create(**params)
        except anthropic.AuthenticationError as exc:
            logger.error("ai.provider_auth_failed", status=exc.status_code)
            raise ProviderError(
                "The configured Claude API key was rejected. Check ANTHROPIC_API_KEY.",
                code="provider_auth_failed",
            ) from exc
        except anthropic.PermissionDeniedError as exc:
            logger.error("ai.provider_permission_denied", status=exc.status_code)
            raise ProviderError(
                "The Claude API key is not allowed to use this model.",
                code="provider_permission_denied",
            ) from exc
        except anthropic.RateLimitError as exc:
            retry_after = exc.response.headers.get("retry-after", "30")
            raise RateLimitedError(
                "Claude is rate limiting requests. Try again shortly.",
                retry_after_seconds=int(retry_after) if retry_after.isdigit() else 30,
            ) from exc
        except anthropic.BadRequestError as exc:
            logger.error("ai.provider_bad_request", detail=str(exc.message)[:500])
            if _is_billing_error(exc):
                raise ProviderError(
                    "The Claude account for ANTHROPIC_API_KEY has no API credits left. Add "
                    "credits under Plans & Billing in the Claude Console, then try again.",
                    code="provider_billing",
                ) from exc
            raise ProviderError(
                "Claude rejected the request. Check the agent's configuration.",
                code="provider_bad_request",
            ) from exc
        except anthropic.APIStatusError as exc:
            logger.error("ai.provider_status_error", status=exc.status_code)
            raise ProviderError(
                f"Claude returned an error (HTTP {exc.status_code}). Try again later.",
                upstream_status=exc.status_code,
            ) from exc
        except anthropic.APITimeoutError as exc:
            raise ProviderError("Claude did not respond in time.", code="provider_timeout") from exc
        except anthropic.APIConnectionError as exc:
            logger.error("ai.provider_unreachable", error_type=type(exc).__name__)
            raise ProviderError("Could not reach Claude.", code="provider_unreachable") from exc

        return _to_result(response)

    async def check(self) -> ProviderStatus:
        """Verify the key without spending tokens (Models API lookup)."""
        if self._client is None:
            return ProviderStatus(self.provider_id, False, None, NOT_CONFIGURED_MESSAGE)
        try:
            await self._client.models.retrieve(DEFAULT_MODEL_ID)
        except anthropic.AuthenticationError:
            return ProviderStatus(self.provider_id, True, False, "The API key was rejected.")
        except anthropic.APIStatusError as exc:
            return ProviderStatus(
                self.provider_id, True, False, f"Claude returned HTTP {exc.status_code}."
            )
        except anthropic.APIConnectionError:
            return ProviderStatus(self.provider_id, True, False, "Could not reach Claude.")
        return ProviderStatus(self.provider_id, True, True, "Connected.")

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.close()


def _is_billing_error(exc: anthropic.BadRequestError) -> bool:
    """Anthropic reports an exhausted credit balance as a 400 invalid_request_error."""
    return "credit balance" in str(exc.message).lower()


def _to_result(response: Any) -> GenerationResult:
    text = "".join(block.text for block in response.content if block.type == "text")
    stop_raw = str(response.stop_reason or "other")
    stop_reason: StopReason = stop_raw if stop_raw in _KNOWN_STOP_REASONS else "other"  # type: ignore[assignment]

    refusal_category = None
    if stop_reason == "refusal" and getattr(response, "stop_details", None) is not None:
        refusal_category = getattr(response.stop_details, "category", None)

    usage = response.usage
    iterations = getattr(usage, "iterations", None) or []
    fallback_used = any(getattr(entry, "type", None) == "fallback_message" for entry in iterations)

    warnings: list[str] = []
    if stop_reason == "max_tokens":
        warnings.append("The answer was cut off at the agent's output token limit.")
    if stop_reason == "refusal":
        warnings.append("Claude declined this request.")

    return GenerationResult(
        text=text,
        stop_reason=stop_reason,
        model_id=str(response.model),
        usage=TokenUsage(
            input_tokens=int(usage.input_tokens or 0),
            output_tokens=int(usage.output_tokens or 0),
            cache_read_input_tokens=int(getattr(usage, "cache_read_input_tokens", 0) or 0),
            cache_creation_input_tokens=int(getattr(usage, "cache_creation_input_tokens", 0) or 0),
        ),
        fallback_used=fallback_used,
        refusal_category=refusal_category,
        provider_request_id=getattr(response, "_request_id", None),
        warnings=warnings,
        tool_uses=[
            ToolUse(id=b.id, name=b.name, input=dict(b.input or {}))
            for b in response.content
            if b.type == "tool_use"
        ],
        server_tool_uses=[
            ServerToolUse(name=b.name, input=dict(b.input or {}))
            for b in response.content
            if b.type == "server_tool_use"
        ],
        content=list(response.content),
    )
