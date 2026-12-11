"""Deterministic checks on a model's final answer.

These catch answers that are broken in a way code can prove: empty, cut off, not the JSON that
was asked for, or missing the sources the task called for. They don't judge whether prose is
good, so a passing score means "no defect found", not "high quality".
"""

import json
import re
from dataclasses import dataclass
from typing import Any

from app.ai.provider import GenerationResult
from app.intelligence.types import TaskAnalysis

_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class Evaluation:
    score: int  # 0-100
    reason: str | None = None  # why it fell short
    retryable: bool = False  # a stronger model might do better

    @property
    def passed(self) -> bool:
        return self.reason is None


_PASSED = Evaluation(100)


def is_final(result: GenerationResult) -> bool:
    """Whether the turn is an answer, rather than a step towards one."""
    return not result.tool_uses and result.stop_reason not in ("tool_use", "pause_turn")


def parse_json(text: str) -> Any:
    """The JSON value in an answer, allowing a code fence around it. Raises ValueError."""
    fenced = _FENCE.search(text)
    return json.loads(fenced.group(1) if fenced else text)


def _missing_fields(value: Any, fields: tuple[str, ...]) -> bool:
    items = value if isinstance(value, list) else [value]
    return not items or any(
        not isinstance(item, dict) or any(f not in item for f in fields) for item in items
    )


def evaluate(
    result: GenerationResult, analysis: TaskAnalysis, *, used_web: bool = False
) -> Evaluation:
    if result.stop_reason == "refusal":
        # A refusal is the model's decision, not a weakness. It is never sent to another model.
        return Evaluation(0, "refused")
    text = result.text.strip()
    if not text:
        return Evaluation(0, "empty_answer", retryable=True)
    if analysis.requires_structured_output:
        try:
            value = parse_json(text)
        except ValueError:
            return Evaluation(20, "invalid_structured_output", retryable=True)
        if analysis.required_fields and _missing_fields(value, analysis.required_fields):
            return Evaluation(40, "missing_fields", retryable=True)
    if result.stop_reason in ("max_tokens", "other"):
        return Evaluation(50, "incomplete_result", retryable=True)
    if analysis.expects_web_evidence and not used_web and "http" not in text:
        return Evaluation(60, "insufficient_evidence", retryable=True)
    return _PASSED
