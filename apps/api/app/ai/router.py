"""Routes each model request to the provider that serves that model.

Agents pick a model; the model's ``provider`` in the catalog decides whether Claude or Gemini
answers. Any number of providers can be connected at once. ``configured`` is true when at
least one is, and a request for a model whose provider isn't connected fails with a message
that names the missing setting.
"""

from app.ai.anthropic_provider import NOT_CONFIGURED_MESSAGE as CLAUDE_NOT_CONFIGURED
from app.ai.anthropic_provider import AnthropicProvider
from app.ai.catalog import PROVIDER_LABELS, Effort, fit_to_providers, get_model
from app.ai.openai_compat_provider import GEMINI_NOT_CONFIGURED_MESSAGE, GeminiProvider
from app.ai.provider import (
    NO_PROVIDER_MESSAGE,
    GenerationRequest,
    GenerationResult,
    ModelProvider,
    ProviderError,
    ProviderNotConfiguredError,
    ProviderStatus,
)
from app.core.config import Settings

_NOT_CONFIGURED = {"anthropic": CLAUDE_NOT_CONFIGURED, "gemini": GEMINI_NOT_CONFIGURED_MESSAGE}


class ProviderRouter:
    provider_id = "router"

    def __init__(self, providers: dict[str, ModelProvider]) -> None:
        self._providers = providers

    @property
    def configured(self) -> bool:
        return any(p.configured for p in self._providers.values())

    @property
    def configured_providers(self) -> set[str]:
        return {key for key, p in self._providers.items() if p.configured}

    def get(self, provider_key: str) -> ModelProvider | None:
        return self._providers.get(provider_key)

    def _for_model(self, model_id: str) -> ModelProvider:
        model = get_model(model_id)
        if model is None:
            raise ProviderError(f"Model {model_id!r} is not in the catalog.", code="bad_model")
        provider = self._providers.get(model.provider)
        if provider is None or not provider.configured:
            raise ProviderNotConfiguredError(
                _NOT_CONFIGURED.get(model.provider, NO_PROVIDER_MESSAGE)
            )
        return provider

    async def generate(self, request: GenerationRequest) -> GenerationResult:
        return await self._for_model(request.model_id).generate(request)

    def statuses(self) -> list[ProviderStatus]:
        """Each provider's configuration, without contacting it."""
        return [
            ProviderStatus(
                key,
                provider.configured,
                None,
                "Configured. Connection not checked yet."
                if provider.configured
                else _NOT_CONFIGURED.get(key, NO_PROVIDER_MESSAGE),
            )
            for key, provider in self._providers.items()
        ]

    async def check_all(self) -> list[ProviderStatus]:
        return [await provider.check() for provider in self._providers.values()]

    async def check(self) -> ProviderStatus:
        return summarize(await self.check_all())

    async def aclose(self) -> None:
        for provider in self._providers.values():
            await provider.aclose()


def summarize(statuses: list[ProviderStatus]) -> ProviderStatus:
    """One line for places that show a single AI status."""
    configured = [s for s in statuses if s.configured]
    if not configured:
        return ProviderStatus("none", False, None, NO_PROVIDER_MESSAGE)
    reachable_values = [s.reachable for s in configured]
    reachable: bool | None
    if any(r is True for r in reachable_values):
        reachable = True
    elif all(r is False for r in reachable_values):
        reachable = False
    else:
        reachable = None
    detail = "; ".join(
        f"{PROVIDER_LABELS.get(s.provider, s.provider)}: {s.detail}" for s in configured
    )
    return ProviderStatus(",".join(s.provider for s in configured), True, reachable, detail)


def build_model_provider(settings: Settings) -> ProviderRouter:
    return ProviderRouter(
        {
            "anthropic": AnthropicProvider.from_api_key(
                settings.anthropic_api_key.get_secret_value()
                if settings.anthropic_api_key
                else None,
                timeout_seconds=settings.ai_request_timeout_seconds,
                base_url=settings.anthropic_base_url,
            ),
            "gemini": GeminiProvider(
                settings.gemini_api_key.get_secret_value() if settings.gemini_api_key else None,
                base_url=settings.gemini_base_url,
                timeout_seconds=settings.ai_request_timeout_seconds,
            ),
        }
    )


def providers_from_settings(settings: Settings) -> set[str]:
    """Providers with a key configured, without building clients."""
    keys = {"anthropic": settings.anthropic_api_key, "gemini": settings.gemini_api_key}
    return {name for name, key in keys.items() if key is not None and key.get_secret_value()}


def fit_template_config(
    model_id: str, effort: Effort, tools: list[str], settings: Settings
) -> tuple[str, Effort, list[str]]:
    """A built-in agent's model, effort and tools, adjusted to the connected providers."""
    from app.tools.builtin import TOOLS

    server_only = {tool.name: "anthropic" for tool in TOOLS.all() if tool.kind == "server"}
    return fit_to_providers(
        model_id, effort, tools, providers_from_settings(settings), provider_only_tools=server_only
    )


def connected_providers(provider: ModelProvider) -> set[str]:
    """Providers that can run models now (any provider object, including test fakes)."""
    if isinstance(provider, ProviderRouter):
        return provider.configured_providers
    return {"anthropic"} if provider.configured else set()
