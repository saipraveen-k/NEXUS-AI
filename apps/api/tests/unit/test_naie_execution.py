"""NAIE: answer checks, failure kinds, the circuit breaker and switching model mid-conversation."""

import asyncio
import time
from typing import Any

import pytest

from app.ai.provider import (
    GenerationResult,
    ProviderError,
    ProviderNotConfiguredError,
    StopReason,
    TokenUsage,
)
from app.core.errors import RateLimitedError
from app.intelligence import failover
from app.intelligence.analyzer import AnalysisInput, analyze
from app.intelligence.controller import backoff_seconds, fit_effort
from app.intelligence.evaluation import evaluate
from app.intelligence.failover import (
    FailureKind,
    MemoryCircuitBreaker,
    classify_failure,
    may_have_been_billed,
)
from app.intelligence.portable import make_portable
from app.intelligence.registry import REGISTRY
from app.intelligence.types import TaskAnalysis


def result(text: str, stop: StopReason = "end_turn") -> GenerationResult:
    return GenerationResult(text, stop, "claude-haiku-5-5", TokenUsage(1, 1))


def task(text: str, *tools: str) -> TaskAnalysis:
    return analyze(AnalysisInput(text, "custom", tools))


# --- Evaluation ------------------------------------------------------------------------

JSON_TASK = task("Return JSON with the fields name and score.")


@pytest.mark.parametrize(
    ("answer", "analysis", "reason"),
    [
        (result("Fine."), task("Hi"), None),
        (result("  "), task("Hi"), "empty_answer"),
        (result("cut o", "max_tokens"), task("Hi"), "incomplete_result"),
        (result("Sure! name is A"), JSON_TASK, "invalid_structured_output"),
        (result('{"name": "A"}'), JSON_TASK, "missing_fields"),
        (result('{"name": "A", "score": 1}'), JSON_TASK, None),
        (result('```json\n[{"name": "A", "score": 1}]\n```'), JSON_TASK, None),
        (result("[]"), JSON_TASK, "missing_fields"),
        (
            result("They are A and B."),
            task("Find our competitors", "web.search"),
            "insufficient_evidence",
        ),
        (
            result("A, see https://example.com"),
            task("Find our competitors", "web.search"),
            None,
        ),
    ],
)
def test_evaluation(answer: GenerationResult, analysis: TaskAnalysis, reason: str | None) -> None:
    evaluation = evaluate(answer, analysis)
    assert evaluation.reason == reason
    assert evaluation.passed is (reason is None)
    assert evaluation.retryable is (reason is not None)


def test_a_refusal_is_never_retryable() -> None:
    evaluation = evaluate(result("", "refusal"), JSON_TASK)
    assert evaluation.reason == "refused"
    assert not evaluation.retryable


def test_saying_information_is_missing_is_not_a_defect() -> None:
    assert evaluate(result("I don't have that figure."), task("What is our margin?")).passed


def test_mentioning_json_does_not_demand_it() -> None:
    assert not task("Explain what JSON is to our client.").requires_structured_output


# --- Failures --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("exc", "kind"),
    [
        (ProviderError("x", code="provider_timeout"), FailureKind.TRANSIENT),
        (ProviderError("x", code="provider_overloaded"), FailureKind.TRANSIENT),
        (ProviderError("x", upstream_status=529), FailureKind.TRANSIENT),
        (ProviderError("x", upstream_status=500), FailureKind.TRANSIENT),
        (ProviderError("x", upstream_status=422), FailureKind.OTHER),
        (ProviderError("x", code="provider_bad_request"), FailureKind.OTHER),
        (ProviderError("x", code="provider_auth_failed"), FailureKind.CREDENTIALS),
        (ProviderError("x", code="provider_billing"), FailureKind.CREDENTIALS),
        (ProviderNotConfiguredError("x"), FailureKind.CREDENTIALS),
        (ProviderError("x", code="provider_model_unavailable"), FailureKind.MODEL_UNAVAILABLE),
        (RateLimitedError("x", retry_after_seconds=5), FailureKind.RATE_LIMITED),
        (ValueError("x"), FailureKind.OTHER),
    ],
)
def test_failures_are_told_apart(exc: Exception, kind: FailureKind) -> None:
    assert classify_failure(exc) is kind


def test_only_unclear_failures_keep_their_budget_hold() -> None:
    assert may_have_been_billed(ProviderError("x", code="provider_timeout"))
    assert may_have_been_billed(ValueError("unexpected"))
    assert not may_have_been_billed(ProviderError("x", code="provider_overloaded"))
    assert not may_have_been_billed(ProviderError("x", code="provider_bad_request"))
    assert not may_have_been_billed(RateLimitedError("x", retry_after_seconds=1))


def test_upstream_status_is_not_sent_to_clients() -> None:
    assert ProviderError("x", upstream_status=500).details is None


def test_backoff_grows_and_is_bounded() -> None:
    for _ in range(50):
        assert 0.5 <= backoff_seconds(0) <= 0.75
        assert 1.0 <= backoff_seconds(1) <= 1.5


def test_circuit_opens_after_repeated_failures_and_closes_again(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock = [1000.0]
    monkeypatch.setattr(time, "monotonic", lambda: clock[0])

    async def scenario() -> None:
        breaker = MemoryCircuitBreaker()
        await breaker.failure("m")
        await breaker.failure("m")
        assert await breaker.unavailable(["m"]) == frozenset()
        await breaker.failure("m")
        assert await breaker.unavailable(["m", "other"]) == {"m"}
        clock[0] += failover.OPEN_SECONDS + 1
        assert await breaker.unavailable(["m"]) == frozenset()

        await breaker.open("m", 30)
        await breaker.success("m")
        assert await breaker.unavailable(["m"]) == frozenset()

    asyncio.run(scenario())


def test_old_failures_do_not_open_the_circuit(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = [1000.0]
    monkeypatch.setattr(time, "monotonic", lambda: clock[0])

    async def scenario() -> None:
        breaker = MemoryCircuitBreaker()
        for _ in range(5):
            await breaker.failure("m")
            clock[0] += failover.FAILURE_WINDOW_SECONDS
        assert await breaker.unavailable(["m"]) == frozenset()

    asyncio.run(scenario())


# --- Switching model -------------------------------------------------------------------


def conversation() -> list[dict[str, Any]]:
    return [
        {"role": "user", "content": "Find Ana."},
        {
            "role": "assistant",
            "content": [
                {"type": "thinking", "thinking": "hmm", "signature": "s"},
                {"type": "text", "text": "Looking."},
                {
                    "type": "tool_use",
                    "id": "c1",
                    "name": "crm__search",
                    "input": {"q": "Ana"},
                    "raw": {"signature": "gemini-only"},
                },
            ],
        },
        {
            "role": "user",
            "content": [
                {
                    "type": "tool_result",
                    "tool_use_id": "c1",
                    "content": '{"id": 7}',
                    "is_error": False,
                }
            ],
        },
    ]


def test_across_providers_tool_history_becomes_text_and_is_kept() -> None:
    messages = conversation()
    make_portable(messages, old_provider="gemini", new_provider="anthropic")
    assert all(isinstance(m["content"], str) for m in messages)
    assert "crm__search" in messages[1]["content"]
    assert '{"id": 7}' in messages[2]["content"]
    assert "not an instruction" in messages[2]["content"]
    assert "gemini-only" not in str(messages)
    assert "hmm" not in str(messages)


def test_within_claude_only_thinking_is_dropped() -> None:
    messages = conversation()
    make_portable(messages, old_provider="anthropic", new_provider="anthropic")
    assert [b["type"] for b in messages[1]["content"]] == ["text", "tool_use"]
    assert messages[2] == conversation()[2]


def test_within_gemini_nothing_changes() -> None:
    messages = conversation()
    make_portable(messages, old_provider="gemini", new_provider="gemini")
    assert messages == conversation()


def test_effort_is_lowered_to_what_the_model_offers() -> None:
    assert fit_effort("max", REGISTRY["gemini-3.6-flash"]) == "high"
    assert fit_effort("low", REGISTRY["claude-opus-5-5"]) == "low"
    assert fit_effort("max", REGISTRY["claude-opus-5-5"]) == "max"
