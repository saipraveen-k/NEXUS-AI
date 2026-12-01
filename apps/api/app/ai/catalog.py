"""Allowlisted models agents may use.

Agents can only be configured with models listed here; anything else is
rejected at validation time. Capabilities are recorded explicitly so the API
never sends a parameter a model rejects (for example, current Claude models
return 400 for ``temperature`` and control reasoning depth through ``effort``).
"""

from dataclasses import dataclass
from typing import Literal

ProviderId = Literal["anthropic"]
Effort = Literal["low", "medium", "high", "xhigh", "max"]

ALL_EFFORTS: tuple[Effort, ...] = ("low", "medium", "high", "xhigh", "max")


@dataclass(frozen=True, slots=True)
class ModelSpec:
    id: str
    provider: ProviderId
    display_name: str
    description: str
    context_window: int
    max_output_tokens: int
    efforts: tuple[Effort, ...]
    default_effort: Effort
    supports_temperature: bool
    # Server-side refusal fallback (beta `server-side-fallback-2026-07-01`, `fallbacks="default"`).
    supports_refusal_fallback: bool
    input_usd_per_mtok: float
    output_usd_per_mtok: float


MODELS: tuple[ModelSpec, ...] = (
    ModelSpec(
        id="claude-opus-5-5",
        provider="anthropic",
        display_name="Claude Opus 5.5",
        description="Default. Strong reasoning for planning, research and analysis.",
        context_window=1_000_000,
        max_output_tokens=128_000,
        efforts=ALL_EFFORTS,
        default_effort="medium",
        supports_temperature=False,
        supports_refusal_fallback=True,
        input_usd_per_mtok=4.0,
        output_usd_per_mtok=20.0,
    ),
    ModelSpec(
        id="claude-sonnet-5-5",
        provider="anthropic",
        display_name="Claude Sonnet 5.5",
        description="Fast and capable for everyday agent work.",
        context_window=1_000_000,
        max_output_tokens=128_000,
        efforts=ALL_EFFORTS,
        default_effort="high",
        supports_temperature=False,
        supports_refusal_fallback=True,
        input_usd_per_mtok=2.0,
        output_usd_per_mtok=10.0,
    ),
    ModelSpec(
        id="claude-haiku-5-5",
        provider="anthropic",
        display_name="Claude Haiku 5.5",
        description="Lowest cost for high-volume, simple tasks.",
        context_window=1_000_000,
        max_output_tokens=128_000,
        efforts=ALL_EFFORTS,
        default_effort="medium",
        supports_temperature=False,
        supports_refusal_fallback=False,
        input_usd_per_mtok=0.10,
        output_usd_per_mtok=0.50,
    ),
    ModelSpec(
        id="claude-fable-5-2",
        provider="anthropic",
        display_name="Claude Fable 5.2",
        description="Most capable; for the hardest long-horizon work. Highest cost.",
        context_window=1_000_000,
        max_output_tokens=128_000,
        efforts=ALL_EFFORTS,
        default_effort="high",
        supports_temperature=False,
        supports_refusal_fallback=True,
        input_usd_per_mtok=8.0,
        output_usd_per_mtok=40.0,
    ),
)

DEFAULT_MODEL_ID = "claude-opus-5-5"
_BY_ID = {model.id: model for model in MODELS}


def get_model(model_id: str) -> ModelSpec | None:
    return _BY_ID.get(model_id)


def estimate_cost_usd(model: ModelSpec, *, input_tokens: int, output_tokens: int) -> float:
    """List-price estimate for display. Billing of record comes from the provider."""
    return round(
        input_tokens / 1_000_000 * model.input_usd_per_mtok
        + output_tokens / 1_000_000 * model.output_usd_per_mtok,
        6,
    )
