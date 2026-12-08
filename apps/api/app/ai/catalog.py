"""Allowlisted models agents may use.

Agents can only be configured with models listed here; anything else is
rejected at validation time. Capabilities are recorded explicitly so the API
never sends a parameter a model rejects (for example, current Claude models
return 400 for ``temperature`` and control reasoning depth through ``effort``).
"""

from dataclasses import dataclass
from typing import Literal

ProviderId = Literal["anthropic", "gemini"]
Effort = Literal["low", "medium", "high", "xhigh", "max"]

ALL_EFFORTS: tuple[Effort, ...] = ("low", "medium", "high", "xhigh", "max")
PROVIDER_LABELS: dict[str, str] = {"anthropic": "Claude (Anthropic)", "gemini": "Gemini (Google)"}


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
    # Gemini models through Google's OpenAI-compatible endpoint. Costs are 0 because the
    # free tier is what this integration targets; paid-tier prices are not tracked here.
    ModelSpec(
        id="gemini-4-hydrogen",
        provider="gemini",
        display_name="Gemini 4 Hydrogen",
        description="Google's most capable Gemini model. Often busy on the free tier.",
        context_window=1_000_000,
        max_output_tokens=64_000,
        efforts=("low", "medium", "high", "xhigh"),
        default_effort="medium",
        supports_temperature=True,
        supports_refusal_fallback=False,
        input_usd_per_mtok=0.0,
        output_usd_per_mtok=0.0,
    ),
    ModelSpec(
        id="gemini-3.6-flash",
        provider="gemini",
        display_name="Gemini 3.6 Flash",
        description="Fast, reliable general-purpose model. The default for Gemini agents.",
        context_window=1_000_000,
        max_output_tokens=64_000,
        efforts=("low", "medium", "high"),
        default_effort="medium",
        supports_temperature=True,
        supports_refusal_fallback=False,
        input_usd_per_mtok=0.0,
        output_usd_per_mtok=0.0,
    ),
    ModelSpec(
        id="gemini-3.5-flash-lite",
        provider="gemini",
        display_name="Gemini 3.5 Flash-Lite",
        description="Lightest Gemini model, for simple high-volume tasks.",
        context_window=1_000_000,
        max_output_tokens=64_000,
        efforts=("low", "medium", "high"),
        default_effort="low",
        supports_temperature=True,
        supports_refusal_fallback=False,
        input_usd_per_mtok=0.0,
        output_usd_per_mtok=0.0,
    ),
)

DEFAULT_MODEL_ID = "claude-opus-5-5"
# The model used for built-in agents when their template's provider isn't connected.
PROVIDER_DEFAULT_MODEL: dict[str, str] = {
    "anthropic": DEFAULT_MODEL_ID,
    "gemini": "gemini-3.6-flash",
}
_BY_ID = {model.id: model for model in MODELS}


def get_model(model_id: str) -> ModelSpec | None:
    return _BY_ID.get(model_id)


def fit_to_providers(
    model_id: str,
    effort: Effort,
    tools: list[str],
    available: set[str],
    *,
    provider_only_tools: dict[str, str],
) -> tuple[str, Effort, list[str]]:
    """Pick a model a connected provider can run, for agents created from templates.

    Keeps the template's model if its provider is connected (or if nothing is connected,
    so the template stays as written). Otherwise switches to the first connected
    provider's default model, keeps the effort if that model supports it, and drops tools
    that only the original provider can run (``provider_only_tools`` maps tool → provider).
    """
    model = get_model(model_id)
    if model is None or not available or model.provider in available:
        return model_id, effort, tools
    provider = next(p for p in PROVIDER_DEFAULT_MODEL if p in available)
    replacement = _BY_ID[PROVIDER_DEFAULT_MODEL[provider]]
    new_effort = effort if effort in replacement.efforts else replacement.default_effort
    kept = [t for t in tools if provider_only_tools.get(t, provider) == provider]
    return replacement.id, new_effort, kept


def estimate_cost_usd(model: ModelSpec, *, input_tokens: int, output_tokens: int) -> float:
    """List-price estimate for display. Billing of record comes from the provider."""
    return round(
        input_tokens / 1_000_000 * model.input_usd_per_mtok
        + output_tokens / 1_000_000 * model.output_usd_per_mtok,
        6,
    )
