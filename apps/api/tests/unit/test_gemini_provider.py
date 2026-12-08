"""Gemini through the OpenAI-compatible endpoint: request and response translation, the
tool-call round trip (including thought signatures), error mapping, routing and model fit."""

import asyncio
import json
from collections.abc import Callable, Iterator
from typing import Any

import httpx2
import pytest
from pydantic import ValidationError

from app.ai import openai_compat_provider as gemini
from app.ai.catalog import fit_to_providers
from app.ai.provider import (
    GenerationRequest,
    ProviderError,
    ProviderNotConfiguredError,
    ProviderStatus,
    user_text,
)
from app.ai.router import ProviderRouter, summarize
from app.core.errors import RateLimitedError
from app.schemas.agents import AgentConfig
from app.tools.builtin import TOOLS

MODEL = "gemini-4-hydrogen"


class Recorder:
    def __init__(self, *responses: httpx2.Response) -> None:
        self.responses = list(responses)
        self.requests: list[httpx2.Request] = []

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        return self.responses.pop(0)

    def body(self, index: int = -1) -> dict[str, Any]:
        result: dict[str, Any] = json.loads(self.requests[index].content)
        return result


@pytest.fixture
def mock(monkeypatch: pytest.MonkeyPatch) -> Iterator[Callable[..., Recorder]]:
    def install(*responses: httpx2.Response) -> Recorder:
        recorder = Recorder(*responses)
        gemini.set_transport(httpx2.MockTransport(recorder))
        return recorder

    monkeypatch.setattr(gemini, "RETRY_DELAYS_SECONDS", (0.0, 0.0))
    yield install
    gemini.set_transport(None)


def _provider(key: str | None = "test-key") -> gemini.GeminiProvider:
    return gemini.GeminiProvider(
        key, base_url="https://gemini.test/v1beta/openai/", timeout_seconds=5
    )


def _run(coro: Any) -> Any:
    return asyncio.run(coro)


def _request(**overrides: Any) -> GenerationRequest:
    base: dict[str, Any] = {
        "model_id": MODEL,
        "system": "You are the Sales Agent.",
        "messages": [user_text("How many contacts do we have?")],
        "max_output_tokens": 4000,
        "effort": "medium",
        "tools": [TOOLS.get("crm.search_contacts").provider_definition()],  # type: ignore[union-attr]
    }
    return GenerationRequest(**{**base, **overrides})


def _completion(message: dict[str, Any], finish: str = "stop", **usage: int) -> httpx2.Response:
    return httpx2.Response(
        200,
        json={
            "id": "resp-1",
            "choices": [{"index": 0, "message": message, "finish_reason": finish}],
            "usage": {"prompt_tokens": 120, "completion_tokens": 30, "total_tokens": 170, **usage},
        },
    )


def test_request_is_translated_for_gemini(mock: Callable[..., Recorder]) -> None:
    recorder = mock(_completion({"role": "assistant", "content": "We have 3 contacts."}))
    web_search = TOOLS.get("web.search").provider_definition()  # type: ignore[union-attr]
    result = _run(_provider().generate(_request(tools=[*_request().tools, web_search])))

    request = recorder.requests[0]
    assert str(request.url) == "https://gemini.test/v1beta/openai/chat/completions"
    assert request.headers["Authorization"] == "Bearer test-key"
    body = recorder.body()
    assert body["model"] == MODEL
    assert body["reasoning_effort"] == "medium"
    assert body["max_tokens"] == 4000
    assert body["messages"][0] == {"role": "system", "content": "You are the Sales Agent."}
    assert body["messages"][1] == {"role": "user", "content": "How many contacts do we have?"}
    # Claude's server-run web search can't run on Gemini, so it is not offered.
    assert [t["function"]["name"] for t in body["tools"]] == ["crm__search_contacts"]
    params = body["tools"][0]["function"]["parameters"]
    text = json.dumps(params)
    for keyword in ("$ref", "$defs", "additionalProperties", "title", "anyOf", "maxLength"):
        assert keyword not in text
    assert params["properties"]["stage"]["enum"][0] == "lead"  # $ref inlined, null branch dropped
    assert params["required"] == []  # both fields have defaults, so the model may omit them

    assert result.text == "We have 3 contacts."
    assert result.stop_reason == "end_turn"
    assert result.model_id == MODEL
    assert result.usage.input_tokens == 120
    assert result.usage.output_tokens == 50  # thinking counted from the total


def test_tool_call_round_trip_keeps_thought_signatures(mock: Callable[..., Recorder]) -> None:
    call = {
        "id": "call-1",
        "type": "function",
        "function": {"name": "crm__search_contacts", "arguments": '{"query": "acme"}'},
        "extra_content": {"google": {"thought_signature": "sig-abc"}},
    }
    recorder = mock(
        _completion({"role": "assistant", "content": None, "tool_calls": [call]}),
        _completion({"role": "assistant", "content": "Acme Ltd is a customer."}),
    )
    provider = _provider()
    first = _run(provider.generate(_request()))
    assert first.stop_reason == "tool_use"
    assert first.tool_uses[0].name == "crm__search_contacts"
    assert first.tool_uses[0].input == {"query": "acme"}

    # The engine appends the assistant content unchanged, then the tool results.
    messages = [
        user_text("Who is Acme?"),
        {"role": "assistant", "content": first.content},
        {
            "role": "user",
            "content": [
                {"type": "tool_result", "tool_use_id": "call-1", "content": '[{"name": "Acme"}]'},
            ],
        },
    ]
    second = _run(provider.generate(_request(messages=messages)))
    assert second.text == "Acme Ltd is a customer."

    sent = recorder.body(1)["messages"]
    assert sent[2]["role"] == "assistant"
    assert sent[2]["tool_calls"] == [call]  # sent back exactly, signature included
    assert sent[3] == {"role": "tool", "tool_call_id": "call-1", "content": '[{"name": "Acme"}]'}


def test_tool_errors_and_missing_ids_are_handled(mock: Callable[..., Recorder]) -> None:
    call = {"type": "function", "function": {"name": "crm__search_contacts", "arguments": "{bad"}}
    mock(_completion({"role": "assistant", "content": "", "tool_calls": [call]}))
    result = _run(_provider().generate(_request()))
    assert result.tool_uses[0].id.startswith("call_")
    assert result.tool_uses[0].input == {}  # invalid JSON → empty input, rejected by validation

    messages = gemini.to_openai_messages(
        "sys",
        [
            {
                "role": "user",
                "content": [
                    {"type": "tool_result", "tool_use_id": "x", "content": "No", "is_error": True}
                ],
            }
        ],
    )
    assert messages[1]["content"] == "Error: No"


@pytest.mark.parametrize(
    ("status", "message", "code"),
    [
        (400, "API key not valid. Please pass a valid API key.", "provider_auth_failed"),
        (403, "Permission denied", "provider_auth_failed"),
        (404, "models/gemini-4-hydrogen is not found", "provider_model_unavailable"),
        (400, "secret upstream detail", "provider_bad_request"),
        (501, "secret upstream detail", "provider_error"),
    ],
)
def test_errors_map_to_safe_messages(
    mock: Callable[..., Recorder], status: int, message: str, code: str
) -> None:
    mock(httpx2.Response(status, json=[{"error": {"code": status, "message": message}}]))
    with pytest.raises(ProviderError) as info:
        _run(_provider().generate(_request()))
    assert info.value.code == code
    assert "secret upstream detail" not in info.value.message


def test_free_tier_limit_is_a_rate_limit(mock: Callable[..., Recorder]) -> None:
    mock(httpx2.Response(429, json={"error": {"message": "Resource exhausted"}}))
    with pytest.raises(RateLimitedError) as info:
        _run(_provider().generate(_request()))
    assert "free tier" in info.value.message
    assert info.value.headers["Retry-After"] == "60"


def test_check_lists_models_without_spending_tokens(mock: Callable[..., Recorder]) -> None:
    recorder = mock(
        httpx2.Response(200, json={"data": [{"id": "models/gemini-4-hydrogen"}]}),
        httpx2.Response(400, json={"error": {"message": "API key not valid"}}),
    )
    ok = _run(_provider().check())
    assert (ok.configured, ok.reachable, ok.detail) == (True, True, "Connected.")
    assert recorder.requests[0].url.path.endswith("/models")
    bad = _run(_provider().check())
    assert bad.reachable is False

    missing = _run(_provider(None).check())
    assert missing.configured is False
    assert "GEMINI_API_KEY" in missing.detail
    with pytest.raises(ProviderNotConfiguredError):
        _run(_provider(None).generate(_request()))


class _Fake:
    def __init__(self, provider_id: str, configured: bool) -> None:
        self.provider_id = provider_id
        self._configured = configured
        self.calls = 0

    @property
    def configured(self) -> bool:
        return self._configured

    async def generate(self, request: GenerationRequest) -> Any:
        self.calls += 1
        return request.model_id

    async def check(self) -> ProviderStatus:
        return ProviderStatus(self.provider_id, self._configured, True, "Connected.")

    async def aclose(self) -> None:
        return None


def test_router_sends_each_model_to_its_provider() -> None:
    claude, gem = _Fake("anthropic", False), _Fake("gemini", True)
    router = ProviderRouter({"anthropic": claude, "gemini": gem})
    assert router.configured is True
    assert router.configured_providers == {"gemini"}
    assert _run(router.generate(_request())) == MODEL
    assert gem.calls == 1
    with pytest.raises(ProviderNotConfiguredError) as info:
        _run(router.generate(_request(model_id="claude-opus-5-5")))
    assert "ANTHROPIC_API_KEY" in info.value.message

    summary = summarize([s for s in router.statuses()])
    assert summary.configured is True
    assert summary.provider == "gemini"
    nothing = summarize([ProviderStatus("anthropic", False, None, "x")])
    assert nothing.configured is False
    assert "GEMINI_API_KEY" in nothing.detail


def test_templates_switch_to_a_connected_provider() -> None:
    server_only = {"web.search": "anthropic", "web.fetch": "anthropic"}
    tools = ["crm.search_contacts", "web.search", "web.fetch"]
    assert fit_to_providers(
        "claude-opus-5-5", "high", tools, {"gemini"}, provider_only_tools=server_only
    ) == ("gemini-3.6-flash", "high", ["crm.search_contacts"])
    # Max effort isn't available on Gemini, so the model's default is used.
    assert fit_to_providers(
        "claude-opus-5-5", "max", [], {"gemini"}, provider_only_tools=server_only
    ) == ("gemini-3.6-flash", "medium", [])
    unchanged = ("claude-opus-5-5", "high", tools)
    for available in ({"anthropic", "gemini"}, set()):
        result = fit_to_providers(
            "claude-opus-5-5", "high", tools, available, provider_only_tools=server_only
        )
        assert result == unchanged


def test_claude_only_tools_are_refused_for_gemini_agents() -> None:
    config = {
        "instructions": "Answer questions about the pipeline using the CRM tools.",
        "model_id": MODEL,
        "effort": "medium",
        "tools": ["crm.search_contacts", "web.search"],
    }
    with pytest.raises(ValidationError, match="only work with Claude models"):
        AgentConfig.model_validate(config)
    ok = AgentConfig.model_validate({**config, "tools": ["crm.search_contacts"]})
    assert ok.model_id == MODEL
    with pytest.raises(ValidationError, match="does not support effort"):
        AgentConfig.model_validate({**config, "tools": [], "effort": "max"})


def test_temporary_overload_is_retried(mock: Callable[..., Recorder]) -> None:
    busy = {"error": {"code": 503, "message": "high demand"}}
    recorder = mock(
        httpx2.Response(503, json=busy),
        _completion({"role": "assistant", "content": "Done."}),
    )
    assert _run(_provider().generate(_request())).text == "Done."
    assert len(recorder.requests) == 2

    recorder = mock(*(httpx2.Response(503, json=busy) for _ in range(3)))
    with pytest.raises(ProviderError) as info:
        _run(_provider().generate(_request()))
    assert info.value.code == "provider_overloaded"
    assert len(recorder.requests) == 3  # first try plus two retries, then give up
