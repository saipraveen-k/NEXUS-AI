"""Claude provider: the real Anthropic SDK against a mock HTTP transport.

These tests pin the exact request NEXUS AI sends and how responses and errors
are interpreted. No network access and no API key are needed.
"""

import asyncio
import json
from collections.abc import Callable
from typing import Any

import httpx2
import pytest
from anthropic import DefaultAsyncHttpxClient

from app.ai.anthropic_provider import FALLBACK_BETA, AnthropicProvider
from app.ai.provider import (
    GenerationRequest,
    ProviderError,
    ProviderNotConfiguredError,
    user_text,
)
from app.core.errors import RateLimitedError
from app.tools.builtin import TOOLS

Handler = Callable[[httpx2.Request], httpx2.Response]


def _message(**overrides: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "id": "msg_test",
        "type": "message",
        "role": "assistant",
        "model": "claude-opus-5-5",
        "content": [{"type": "text", "text": "Hello from Claude."}],
        "stop_reason": "end_turn",
        "stop_sequence": None,
        "usage": {"input_tokens": 120, "output_tokens": 30},
    }
    body.update(overrides)
    return body


class Recorder:
    def __init__(self, response: httpx2.Response) -> None:
        self.response = response
        self.requests: list[httpx2.Request] = []

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        return self.response

    @property
    def body(self) -> dict[str, Any]:
        data: dict[str, Any] = json.loads(self.requests[-1].content)
        return data


def _provider(handler: Handler) -> AnthropicProvider:
    client = DefaultAsyncHttpxClient(transport=httpx2.MockTransport(handler))
    return AnthropicProvider.from_api_key("sk-ant-test-key", timeout_seconds=10, http_client=client)


def _request(model_id: str = "claude-opus-5-5", **overrides: Any) -> GenerationRequest:
    params: dict[str, Any] = {
        "model_id": model_id,
        "system": "SYSTEM PROMPT",
        "messages": [user_text("Hi")],
        "max_output_tokens": 2000,
        "effort": "high",
    }
    params.update(overrides)
    return GenerationRequest(**params)


def _run(coro: Any) -> Any:
    return asyncio.run(coro)


def test_request_shape_for_opus_uses_effort_and_refusal_fallbacks() -> None:
    recorder = Recorder(httpx2.Response(200, json=_message()))
    result = _run(_provider(recorder).generate(_request()))

    body = recorder.body
    assert body["model"] == "claude-opus-5-5"
    assert body["max_tokens"] == 2000
    assert body["system"] == "SYSTEM PROMPT"
    assert body["messages"] == [{"role": "user", "content": "Hi"}]
    assert body["output_config"] == {"effort": "high"}
    assert body["fallbacks"] == "default"
    # Current models reject these; they must never be sent.
    assert "temperature" not in body
    assert "thinking" not in body
    assert FALLBACK_BETA in recorder.requests[-1].headers["anthropic-beta"]
    # SDK 2.x sends the key as a bearer credential and pins the API version.
    assert "sk-ant-test-key" in recorder.requests[-1].headers["authorization"]
    assert recorder.requests[-1].headers["anthropic-version"]

    assert result.text == "Hello from Claude."
    assert result.stop_reason == "end_turn"
    assert result.usage.input_tokens == 120
    assert result.usage.output_tokens == 30
    assert result.fallback_used is False


def test_haiku_has_no_server_side_fallback() -> None:
    recorder = Recorder(httpx2.Response(200, json=_message(model="claude-haiku-5-5")))
    _run(_provider(recorder).generate(_request("claude-haiku-5-5")))
    assert "fallbacks" not in recorder.body
    assert FALLBACK_BETA not in recorder.requests[-1].headers.get("anthropic-beta", "")


def test_temperature_is_dropped_for_models_that_reject_it() -> None:
    recorder = Recorder(httpx2.Response(200, json=_message()))
    _run(_provider(recorder).generate(_request(temperature=0.7)))
    assert "temperature" not in recorder.body


def test_fallback_and_refusal_are_reported() -> None:
    fallback = _message(
        model="claude-opus-4-8",
        usage={
            "input_tokens": 10,
            "output_tokens": 5,
            "iterations": [
                {"type": "message", "input_tokens": 5, "output_tokens": 0},
                {"type": "fallback_message", "input_tokens": 5, "output_tokens": 5},
            ],
        },
    )
    result = _run(_provider(Recorder(httpx2.Response(200, json=fallback))).generate(_request()))
    assert result.fallback_used is True
    assert result.model_id == "claude-opus-4-8"

    refusal = _message(
        content=[],
        stop_reason="refusal",
        stop_details={"type": "refusal", "category": "cyber", "explanation": "declined"},
    )
    result = _run(_provider(Recorder(httpx2.Response(200, json=refusal))).generate(_request()))
    assert result.stop_reason == "refusal"
    assert result.refusal_category == "cyber"
    assert result.warnings == ["Claude declined this request."]


def test_max_tokens_stop_is_flagged() -> None:
    truncated = _message(stop_reason="max_tokens")
    result = _run(_provider(Recorder(httpx2.Response(200, json=truncated))).generate(_request()))
    assert result.stop_reason == "max_tokens"
    assert "cut off" in result.warnings[0]


def _error(status: int, error_type: str, headers: dict[str, str] | None = None) -> httpx2.Response:
    return httpx2.Response(
        status,
        json={"type": "error", "error": {"type": error_type, "message": "secret upstream detail"}},
        headers=headers or {},
    )


@pytest.mark.parametrize(
    ("status", "error_type", "code"),
    [
        (401, "authentication_error", "provider_auth_failed"),
        (403, "permission_error", "provider_permission_denied"),
        (400, "invalid_request_error", "provider_bad_request"),
    ],
)
def test_errors_map_to_safe_messages(status: int, error_type: str, code: str) -> None:
    provider = _provider(Recorder(_error(status, error_type)))
    with pytest.raises(ProviderError) as info:
        _run(provider.generate(_request()))
    assert info.value.code == code
    assert "secret upstream detail" not in info.value.message


def test_exhausted_credits_say_so_instead_of_blaming_the_agent() -> None:
    response = httpx2.Response(
        400,
        json={
            "type": "error",
            "error": {
                "type": "invalid_request_error",
                "message": "Your credit balance is too low to access the Anthropic API.",
            },
        },
    )
    with pytest.raises(ProviderError) as info:
        _run(_provider(Recorder(response)).generate(_request()))
    assert info.value.code == "provider_billing"
    assert "credits" in info.value.message
    assert "agent's configuration" not in info.value.message


def test_rate_limit_maps_to_429_with_retry_after() -> None:
    client = DefaultAsyncHttpxClient(
        transport=httpx2.MockTransport(
            lambda _r: _error(
                429, "rate_limit_error", {"retry-after": "7", "x-should-retry": "false"}
            )
        )
    )
    provider = AnthropicProvider.from_api_key("k", timeout_seconds=5, http_client=client)
    with pytest.raises(RateLimitedError) as info:
        _run(provider.generate(_request()))
    assert info.value.headers["Retry-After"] == "7"


def test_unconfigured_provider_refuses_honestly() -> None:
    provider = AnthropicProvider.from_api_key(None, timeout_seconds=5)
    assert provider.configured is False
    with pytest.raises(ProviderNotConfiguredError, match="ANTHROPIC_API_KEY"):
        _run(provider.generate(_request()))
    status = _run(provider.check())
    assert (status.configured, status.reachable) == (False, None)


def test_check_uses_models_api_and_spends_no_tokens() -> None:
    recorder = Recorder(
        httpx2.Response(
            200,
            json={
                "type": "model",
                "id": "claude-opus-5-5",
                "display_name": "Claude Opus 5.5",
                "created_at": "2026-10-01T00:00:00Z",
            },
        )
    )
    status = _run(_provider(recorder).check())
    assert status.reachable is True
    assert recorder.requests[-1].method == "GET"
    assert recorder.requests[-1].url.path.endswith("/v1/models/claude-opus-5-5")

    rejected = _run(_provider(Recorder(_error(401, "authentication_error"))).check())
    assert (rejected.configured, rejected.reachable) == (True, False)


def test_every_tool_sends_only_schema_keywords_claude_strict_mode_accepts() -> None:
    recorder = Recorder(httpx2.Response(200, json=_message()))
    tools = [tool.provider_definition() for tool in TOOLS.all()]
    asyncio.run(_provider(recorder).generate(_request(tools=tools)))

    unsupported = {
        *("minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum", "multipleOf"),
        *("minLength", "maxLength", "pattern", "maxItems", "uniqueItems"),
    }

    def keywords(schema: Any) -> set[str]:
        if isinstance(schema, list):
            return set().union(*map(keywords, schema))
        if not isinstance(schema, dict):
            return set()
        found = set(schema)
        for key, value in schema.items():
            if key in ("properties", "$defs"):
                found |= set().union(*map(keywords, value.values()))
            else:
                found |= keywords(value)
        return found

    strict = [tool for tool in recorder.body["tools"] if tool.get("strict")]
    assert strict
    for tool in strict:
        assert not keywords(tool["input_schema"]) & unsupported, tool["name"]
    # The limit still reaches the model, as text.
    assert "maximum: " in json.dumps(strict)
