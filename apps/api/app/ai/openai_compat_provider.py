"""Google Gemini through its OpenAI-compatible Chat Completions endpoint.

The rest of the platform speaks the Anthropic Messages content-block format (see
``app.ai.provider``). This adapter translates both ways:

* system prompt → a ``system`` message;
* ``tool_use`` blocks ↔ assistant ``tool_calls``; ``tool_result`` blocks → ``tool`` messages;
* tool input schemas are reduced to the JSON Schema subset Gemini accepts (``$ref`` inlined,
  optional ``null`` branches removed, validation-only keywords dropped). The full schema is
  still enforced by the backend when the tool runs, so nothing is loosened.

Tools the provider itself would execute (Claude's web search and fetch) can't run here and
are left out of the request. Raw tool calls are kept and sent back unchanged, because Gemini
attaches thought signatures to them that later turns must return.

Errors are mapped to safe messages; the provider's raw error text is logged, never returned.
"""

import asyncio
import json
import uuid
from typing import Any

import httpx2

from app.ai.catalog import get_model
from app.ai.provider import (
    GenerationRequest,
    GenerationResult,
    Message,
    ProviderError,
    ProviderNotConfiguredError,
    ProviderStatus,
    StopReason,
    TokenUsage,
    ToolUse,
)
from app.core.errors import RateLimitedError
from app.core.logging import get_logger

# Waits before retrying a temporary overload (500/502/503/504). Free-tier traffic is
# deprioritized when Google is busy, so short retries rescue most requests.
RETRY_DELAYS_SECONDS: tuple[float, ...] = (1.0, 3.0)
_RETRYABLE_STATUS = frozenset({500, 502, 503, 504})

logger = get_logger("nexus.ai.gemini")

GEMINI_NOT_CONFIGURED_MESSAGE = (
    "Gemini is not connected. Set GEMINI_API_KEY on the API server and worker, then restart them."
)
# Keywords Gemini's function declarations don't accept. Validation still happens in NEXUS.
_DROPPED_KEYWORDS = {
    "$defs",
    "$schema",
    "title",
    "default",
    "additionalProperties",
    "strict",
    "examples",
    "pattern",
    "minLength",
    "maxLength",
    "format",
}
_REFUSAL_FINISH_REASONS = {"content_filter", "safety", "recitation", "prohibited_content"}

# Tests replace this with an httpx2.MockTransport; production uses the network.
_transport: httpx2.AsyncBaseTransport | None = None


def set_transport(transport: httpx2.AsyncBaseTransport | None) -> None:
    global _transport
    _transport = transport


class GeminiProvider:
    provider_id = "gemini"

    def __init__(self, api_key: str | None, *, base_url: str, timeout_seconds: float) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/") + "/"
        self._timeout = timeout_seconds

    @property
    def configured(self) -> bool:
        return bool(self._api_key)

    def _client(self) -> httpx2.AsyncClient:
        if not self._api_key:
            raise ProviderNotConfiguredError(GEMINI_NOT_CONFIGURED_MESSAGE)
        return httpx2.AsyncClient(
            base_url=self._base_url,
            headers={"Authorization": f"Bearer {self._api_key}"},
            timeout=self._timeout,
            transport=_transport,
        )

    async def generate(self, request: GenerationRequest) -> GenerationResult:
        model = get_model(request.model_id)
        if model is None or model.provider != self.provider_id:
            raise ProviderError(
                f"Model {request.model_id!r} is not a Gemini model in the catalog.",
                code="bad_model",
            )
        tools = [t for t in (_function_tool(d) for d in request.tools) if t is not None]
        body: dict[str, Any] = {
            "model": model.id,
            "messages": to_openai_messages(request.system, request.messages),
            "max_tokens": request.max_output_tokens,
            "reasoning_effort": request.effort,
        }
        if tools:
            body["tools"] = tools
            body["tool_choice"] = "auto"
        if model.supports_temperature and request.temperature is not None:
            body["temperature"] = request.temperature

        async with self._client() as client:
            for attempt, delay in enumerate((*RETRY_DELAYS_SECONDS, None)):
                try:
                    response = await client.post("chat/completions", json=body)
                except httpx2.TimeoutException as exc:
                    raise ProviderError(
                        "Gemini did not respond in time.", code="provider_timeout"
                    ) from exc
                except httpx2.TransportError as exc:
                    logger.error("ai.provider_unreachable", error_type=type(exc).__name__)
                    raise ProviderError(
                        "Could not reach Gemini.", code="provider_unreachable"
                    ) from exc
                if response.status_code not in _RETRYABLE_STATUS or delay is None:
                    break
                logger.warning(
                    "ai.provider_retry",
                    provider="gemini",
                    status=response.status_code,
                    attempt=attempt + 1,
                )
                await asyncio.sleep(delay)
        if response.status_code >= 400:
            raise _error_for(response, model.id)
        try:
            data = response.json()
        except ValueError as exc:
            raise ProviderError("Gemini returned a response that couldn't be read.") from exc
        return to_result(data, requested_model=model.id)

    async def check(self) -> ProviderStatus:
        """Verify the key by listing models (spends no tokens)."""
        if not self._api_key:
            return ProviderStatus(self.provider_id, False, None, GEMINI_NOT_CONFIGURED_MESSAGE)
        async with self._client() as client:
            try:
                response = await client.get("models")
            except httpx2.TransportError:
                return ProviderStatus(self.provider_id, True, False, "Could not reach Gemini.")
        if response.status_code in (400, 401, 403):
            return ProviderStatus(self.provider_id, True, False, "The Gemini API key was rejected.")
        if response.status_code >= 400:
            return ProviderStatus(
                self.provider_id, True, False, f"Gemini returned HTTP {response.status_code}."
            )
        return ProviderStatus(self.provider_id, True, True, "Connected.")

    async def available_models(self) -> set[str]:
        """Model IDs this key can use, as reported by Gemini."""
        async with self._client() as client:
            response = await client.get("models")
        response.raise_for_status()
        return {
            str(item.get("id", "")).removeprefix("models/")
            for item in response.json().get("data", [])
        }

    async def aclose(self) -> None:
        return None


def _error_for(response: httpx2.Response, model_id: str) -> Exception:
    detail = _error_text(response)
    status = response.status_code
    logger.error("ai.provider_error", provider="gemini", status=status, detail=detail[:500])
    lowered = detail.lower()
    if status in (401, 403) or "api key not valid" in lowered or "api_key_invalid" in lowered:
        return ProviderError(
            "The Gemini API key was rejected. Check GEMINI_API_KEY.", code="provider_auth_failed"
        )
    if status == 429:
        retry_after = response.headers.get("retry-after", "60")
        return RateLimitedError(
            "Gemini's request limit was reached (the free tier has per-minute and daily limits). "
            "Try again later.",
            retry_after_seconds=int(retry_after) if retry_after.isdigit() else 60,
        )
    if status == 404:
        return ProviderError(
            f"Gemini doesn't offer the model {model_id!r} to this API key. Choose another "
            "Gemini model for the agent.",
            code="provider_model_unavailable",
        )
    if status == 400:
        return ProviderError(
            "Gemini rejected the request. Check the agent's model and tools.",
            code="provider_bad_request",
        )
    if status == 503:
        return ProviderError(
            f"{model_id} is overloaded at Google right now. Try again in a few minutes, or switch "
            "the agent to another Gemini model.",
            code="provider_overloaded",
        )
    return ProviderError(
        f"Gemini returned an error (HTTP {status}). Try again later.", upstream_status=status
    )


def _error_text(response: httpx2.Response) -> str:
    try:
        payload = response.json()
    except ValueError:
        return response.text
    if isinstance(payload, list) and payload:
        payload = payload[0]
    if isinstance(payload, dict):
        error = payload.get("error", payload)
        if isinstance(error, dict):
            return str(error.get("message") or error.get("status") or error)
    return str(payload)


# --- Request translation -------------------------------------------------------------


def _block(block: Any) -> dict[str, Any]:
    if isinstance(block, dict):
        return block
    dump = getattr(block, "model_dump", None)
    return dump() if callable(dump) else {"type": getattr(block, "type", "unknown")}


def _result_text(block: dict[str, Any]) -> str:
    content = block.get("content", "")
    if isinstance(content, list):
        content = "\n".join(str(part.get("text", "")) for part in content if isinstance(part, dict))
    text = str(content)
    return f"Error: {text}" if block.get("is_error") else text


def to_openai_messages(system: str, messages: list[Message]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = [{"role": "system", "content": system}]
    for message in messages:
        role = message["role"]
        content = message["content"]
        if isinstance(content, str):
            out.append({"role": role, "content": content})
            continue
        blocks = [_block(b) for b in content]
        if role == "assistant":
            text = "".join(str(b.get("text", "")) for b in blocks if b.get("type") == "text")
            calls = [_tool_call(b) for b in blocks if b.get("type") == "tool_use"]
            assistant: dict[str, Any] = {"role": "assistant", "content": text or None}
            if calls:
                assistant["tool_calls"] = calls
            out.append(assistant)
            continue
        texts: list[str] = []
        for b in blocks:
            if b.get("type") == "tool_result":
                out.append(
                    {
                        "role": "tool",
                        "tool_call_id": b.get("tool_use_id"),
                        "content": _result_text(b),
                    }
                )
            elif b.get("type") == "text":
                texts.append(str(b.get("text", "")))
        if texts:
            out.append({"role": role, "content": "\n\n".join(texts)})
    return out


def _tool_call(block: dict[str, Any]) -> dict[str, Any]:
    raw = block.get("raw")
    if isinstance(raw, dict):
        return raw  # unchanged, including Gemini's thought signature
    return {
        "id": block.get("id"),
        "type": "function",
        "function": {"name": block.get("name"), "arguments": json.dumps(block.get("input", {}))},
    }


def _function_tool(definition: dict[str, Any]) -> dict[str, Any] | None:
    schema = definition.get("input_schema")
    if not isinstance(schema, dict):
        return None  # a provider-executed tool (e.g. Claude web search); not available here
    return {
        "type": "function",
        "function": {
            "name": definition["name"],
            "description": definition.get("description", ""),
            "parameters": gemini_schema(schema),
        },
    }


def gemini_schema(schema: dict[str, Any]) -> dict[str, Any]:
    """Reduce a Pydantic JSON schema to what Gemini function declarations accept."""
    defs: dict[str, Any] = schema.get("$defs", {})
    properties = schema.get("properties", {})
    # Fields with a default are optional for the model, even if the strict schema lists them.
    required = [name for name, prop in properties.items() if "default" not in prop]

    def walk(node: Any) -> Any:
        if isinstance(node, list):
            return [walk(item) for item in node]
        if not isinstance(node, dict):
            return node
        if "$ref" in node:
            target = defs.get(str(node["$ref"]).rsplit("/", 1)[-1], {})
            merged = {**target, **{k: v for k, v in node.items() if k != "$ref"}}
            return walk(merged)
        if "anyOf" in node:
            options = [
                o for o in node["anyOf"] if not (isinstance(o, dict) and o.get("type") == "null")
            ]
            if len(options) == 1:
                rest = {k: v for k, v in node.items() if k != "anyOf"}
                return walk({**options[0], **rest})
        result: dict[str, Any] = {}
        for key, value in node.items():
            if key in _DROPPED_KEYWORDS:
                continue
            if key == "properties":
                result[key] = {name: walk(prop) for name, prop in value.items()}
            else:
                result[key] = walk(value)
        fmt = node.get("format")
        if fmt and node.get("type") == "string":
            hint = {"date": "YYYY-MM-DD", "date-time": "ISO 8601 date and time"}.get(fmt, fmt)
            description = str(result.get("description", "")).strip()
            result["description"] = f"{description} (format: {hint})".strip()
        return result

    reduced: dict[str, Any] = walk(schema)
    reduced["type"] = "object"
    reduced["properties"] = reduced.get("properties", {})
    reduced["required"] = required
    return reduced


# --- Response translation ------------------------------------------------------------


def to_result(data: dict[str, Any], *, requested_model: str) -> GenerationResult:
    choices = data.get("choices") or []
    if not choices:
        raise ProviderError("Gemini returned no answer.", code="provider_empty")
    choice = choices[0]
    message = choice.get("message") or {}
    finish = str(choice.get("finish_reason") or "stop").lower()

    content = message.get("content")
    if isinstance(content, list):
        text = "".join(str(part.get("text", "")) for part in content if isinstance(part, dict))
    else:
        text = str(content or "")

    blocks: list[dict[str, Any]] = []
    if text:
        blocks.append({"type": "text", "text": text})
    tool_uses: list[ToolUse] = []
    for raw in message.get("tool_calls") or []:
        function = raw.get("function") or {}
        call_id = str(raw.get("id") or f"call_{uuid.uuid4().hex[:24]}")
        try:
            arguments = json.loads(function.get("arguments") or "{}")
        except json.JSONDecodeError:
            arguments = {}
        if not isinstance(arguments, dict):
            arguments = {}
        name = str(function.get("name", ""))
        stored = {**raw, "id": call_id}
        blocks.append(
            {"type": "tool_use", "id": call_id, "name": name, "input": arguments, "raw": stored}
        )
        tool_uses.append(ToolUse(id=call_id, name=name, input=arguments))

    stop_reason: StopReason
    if tool_uses:
        stop_reason = "tool_use"
    elif finish == "length":
        stop_reason = "max_tokens"
    elif finish in _REFUSAL_FINISH_REASONS:
        stop_reason = "refusal"
    elif finish == "stop":
        stop_reason = "end_turn"
    else:
        stop_reason = "other"

    usage = data.get("usage") or {}
    prompt = int(usage.get("prompt_tokens") or 0)
    completion = int(usage.get("completion_tokens") or 0)
    total = int(usage.get("total_tokens") or 0)
    # Gemini counts its thinking in the total but not always in completion_tokens.
    output = max(completion, total - prompt)

    warnings: list[str] = []
    if stop_reason == "max_tokens":
        warnings.append("The answer was cut off at the agent's output token limit.")
    if stop_reason == "refusal":
        warnings.append("Gemini declined this request.")

    return GenerationResult(
        text=text,
        stop_reason=stop_reason,
        model_id=requested_model,
        usage=TokenUsage(input_tokens=prompt, output_tokens=output),
        provider_request_id=data.get("id"),
        warnings=warnings,
        tool_uses=tool_uses,
        content=blocks,
    )
