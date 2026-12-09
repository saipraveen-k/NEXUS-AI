# AI Provider Integration: Anthropic Claude and Google Gemini

The product brief names Anthropic Claude as the AI provider. The implementation goes further: it has a provider-neutral interface, a router and two providers — Anthropic Claude through the official SDK, and Google Gemini through Google's OpenAI-compatible endpoint. This chapter documents both, distinguishes what has been exercised live from what has only been tested, and separates the current implementation from possible improvements.

> **Status summary.** The provider router and the Gemini provider are *Implemented and verified*: tasks, a workflow and agent test runs ran on `gemini-3.6-flash` on 2026-12-08. The Claude provider is *Requires external credentials or configuration*: the code is complete and unit-tested, the API key was accepted by Anthropic's API, but the account had no API credits, so the two attempted Claude runs failed with `provider_billing` and `provider_bad_request` before any model output.

## Provider abstraction

`apps/api/app/ai/provider.py` defines the contract every provider implements. The rest of the platform speaks the **Anthropic Messages content-block format** — `text`, `tool_use` and `tool_result` blocks — so the Anthropic provider passes messages through almost unchanged and the Gemini provider translates.

Table: The provider-neutral interface (`ai/provider.py`)

| Type | Purpose |
| --- | --- |
| `GenerationRequest` | `model_id`, `system`, `messages`, `max_output_tokens`, `effort`, `temperature`, `tools` |
| `GenerationResult` | `text`, `content` (raw blocks to append), `tool_uses`, `server_tool_uses`, `stop_reason`, `usage`, `model_id`, `fallback_used`, `refusal_category` |
| `TokenUsage` | Input, output, cache-read and cache-creation tokens |
| `ModelProvider` | `generate()`, `check()`, `configured`, `aclose()` |
| `ProviderError` | Typed errors with safe messages and codes |
| `NO_PROVIDER_MESSAGE` | The 503 `provider_not_configured` message used when no key is set |

## The provider router

![The engine sends a `GenerationRequest` to `ProviderRouter`, which looks up the model's `provider` in the catalog: Anthropic models go to `AnthropicProvider` (Messages API, effort, server tools, refusal fallback); Gemini models go to `GeminiProvider` (OpenAI-compatible endpoint, schema sanitising, thought signatures, retries on 5xx); a missing key yields 503 `provider_not_configured`. Both return the same `GenerationResult`. Source: `apps/api/app/ai/router.py`.](../diagrams/svg/new-provider-router.svg "Provider router")

`build_model_provider(settings)` in `ai/router.py` constructs one `ProviderRouter` with both providers at start-up, each given its key (or `None`) from settings. `ProviderRouter.generate` picks the provider from the requested model's catalog entry. If that provider has no key, the request fails with a clear message rather than silently switching provider. The same router reports provider status for the dashboard's platform-status card and for `POST /ai/provider/check`, which makes a minimal authenticated call to each configured provider (feature F-13; both keys passed this check on 2026-12-08).

## The model catalog

Table: Models in `apps/api/app/ai/catalog.py` (with the list prices the catalog uses for cost estimates)

| Model id | Provider | Efforts | Default effort | Input $/MTok | Output $/MTok |
| --- | --- | --- | --- | --- | --- |
| `claude-opus-5-5` (platform default) | anthropic | low – max | medium | 4.00 | 20.00 |
| `claude-sonnet-5-5` | anthropic | low – max | high | 2.00 | 10.00 |
| `claude-haiku-5-5` | anthropic | low – max | medium | 0.10 | 0.50 |
| `claude-fable-5-2` | anthropic | low – max | high | 8.00 | 40.00 |
| `gemini-4-hydrogen` | gemini | low – xhigh | medium | 0.00* | 0.00* |
| `gemini-3.6-flash` | gemini | low – high | medium | 0.00* | 0.00* |
| `gemini-3.5-flash-lite` | gemini | low – high | low | 0.00* | 0.00* |

\* Gemini models are priced at zero in the catalog because the integration targets the free tier; a comment in `catalog.py` says paid-tier prices are not tracked. The Plan & Usage page carries a note to that effect (discrepancy D-13, resolved by documentation).

> **External evidence.** Anthropic's pricing page lists exactly these four Claude models and prices — Fable 5.2 at $8/$40, Opus 5.5 at $4/$20, Sonnet 5.5 at $2/$10 and Haiku 5.5 at $0.10/$0.50 per million input/output tokens for prompts up to 100k tokens — and states that the Claude API "has no free tier" [E43]. All four have a 1M-token context window and 128K maximum output [E44]. Google's pricing page (read through a summarising fetcher, so the figures are a restatement) lists paid-tier prices of $1.50/$7.50 for Gemini 4 Hydrogen, $0.75/$3.75 for Gemini 3.6 Flash through 2026-12-31 rising to $1.50/$7.50 from 2027-01-01, and $0.30/$2.50 for Gemini 3.5 Flash-Lite; the free tier is free of charge but content "is used to improve our products" [E45][E48]. Chapter 38 uses these figures for cost scenarios.

## The Anthropic Claude provider

`AnthropicProvider` (`ai/anthropic_provider.py`) uses the official `anthropic` Python SDK (`AsyncAnthropic`) with the request timeout from `AI_REQUEST_TIMEOUT_SECONDS` (default 120 s) and the SDK's `max_retries=2`.

Table: Anthropic request policy

| Aspect | Implementation |
| --- | --- |
| Reasoning depth | `output_config.effort` from the agent version; temperature and thinking budgets are sent only where the catalog says the model supports them |
| Tool-use protocol | Tool definitions with JSON Schemas (strict where marked); `tool_use` / `tool_result` blocks passed through |
| Server tools | `web.search` and `web.fetch` map to Anthropic's server-side web search and fetch tools; their use is recorded as `tool.server` events. If the server tool loop pauses (`stop_reason = pause_turn`), the engine resends and the provider resumes |
| Refusal fallback | For models that support it, the beta `server-side-fallback-2026-07-01` with `fallbacks="default"`: if the primary model declines, Anthropic re-runs the request on a fallback model in the same call; the engine records a `model.fallback` event |
| Usage | Input, output, cache-read and cache-creation tokens recorded per model turn |
| Prompt caching | The platform preamble is stable text with no timestamps or ids, designed to be a cacheable prefix; cache-read tokens are recorded when the provider reports them |

### Error handling

Every SDK error is mapped to a typed application error with a safe message; the provider's raw error text is logged on the server and never returned to clients.

Table: Anthropic error mapping

| SDK error | Application result |
| --- | --- |
| `AuthenticationError` | `ProviderError` (`provider_auth_failed`): key rejected |
| `PermissionDeniedError` | `ProviderError`: key lacks permission |
| `RateLimitError` | `RateLimitedError` with the provider's `retry-after` (default 30 s) |
| `BadRequestError` about credit balance | `provider_billing`: "The Claude account for ANTHROPIC_API_KEY has no API credits left…" |
| Other `BadRequestError` | `provider_bad_request`: "Claude rejected the request. Check the agent's configuration." |
| `APIStatusError` | "Claude returned an error (HTTP *n*). Try again later." |
| `APITimeoutError` | `provider_timeout` |
| `APIConnectionError` | `provider_unreachable` |

> **Internal evidence.** The `provider_billing` mapping was observed live: on 2026-12-08 a Sales Agent task on a Claude model failed with exactly that message, and the error is stored on the task (`tasks.error_code = provider_billing`). This is the behaviour the platform intends — an honest, actionable failure rather than a silent fallback to another provider.

## The Google Gemini provider

`GeminiProvider` (`ai/openai_compat_provider.py`) calls Google's OpenAI-compatible Chat Completions endpoint (default base URL `https://generativelanguage.googleapis.com/v1beta/openai/`, configurable as `GEMINI_BASE_URL`) with an async HTTP client. Because the platform speaks Anthropic's block format, the adapter translates both ways:

- the system prompt becomes a `system` message;
- `tool_use` blocks become assistant `tool_calls`, and `tool_result` blocks become `tool` messages;
- tool input schemas are reduced to the JSON Schema subset Gemini accepts (`$ref` inlined, optional `null` branches removed, validation-only keywords dropped). The **full** schema is still enforced by the backend's Pydantic validation before any tool runs, so nothing is loosened;
- raw tool calls are kept and sent back unchanged, because Gemini attaches *thought signatures* that later turns must return;
- Claude-only server tools are left out of the request — and are refused at save time for Gemini agents (`test_claude_only_tools_are_refused_for_gemini_agents`).

**Retry behaviour.** HTTP 500, 502, 503 and 504 are retried after 1 s and again after 3 s (`RETRY_DELAYS_SECONDS = (1.0, 3.0)`); a final 503 is reported as `provider_overloaded`. This retry was added on 2026-12-08 after live runs met transient Gemini overload responses. Other statuses map to `provider_auth_failed` (key rejected), `provider_model_unavailable`, `provider_bad_request`, `provider_timeout`, `provider_unreachable` and `provider_empty`.

> **Internal evidence.** `apps/api/tests/unit/test_gemini_provider.py` (14 tests) covers message translation, schema sanitising, thought-signature round trips, retries and safe error mapping. The live runs listed in Chapter 7 — five succeeded tasks with 37,017 input and 9,399 output tokens in total — all used `gemini-3.6-flash`.

## Context construction

Both providers receive the same logical request, built by the engine: the system prompt (platform preamble + role + organization instructions, `ai/prompts.py`), the conversation (up to ten earlier turns plus the task input), the allowlisted tool definitions (plus `delegate_to_agent` for a Supervisor at depth 0), and the per-turn output limit. Chapter 6 lists the order and Chapter 10 shows where it is built.

## Token consumption and usage tracking

Every model turn records a `model.turn` run event with its input and output tokens and the model that answered. Totals are summed per run and per task, and every agent run and test run writes a `usage_records` row (`model_id`, tokens, estimated cost). The Plan & Usage page (`/settings/billing`, `components/insights/usage-view.tsx`) shows usage and estimated cost by model and period. Plan limits are enforced on these records: `plans.require_tokens` stops queued work and new tasks once the organization's monthly token limit is reached (`test_monthly_token_limit_stops_new_model_work`).

> **Analysis.** Estimated cost is computed from catalog list prices (`estimate_cost_usd`); the code comment is explicit that "billing of record comes from the provider". Cache discounts, batch pricing, data-residency multipliers and web-search fees are not modelled, so estimates for Claude will be slightly high where caching applies and low where web search is used ($10 per 1,000 searches [E43]).

## Rate limits

Three layers limit model traffic:

1. **Platform limits** (Redis-backed, `core/rate_limit.py`): 60 tasks per hour per organization (`TASKS_PER_HOUR`) and 30 Agent Studio test runs per hour per organization (`AGENT_TEST_RUNS_PER_HOUR`).
2. **Plan limits**: monthly tokens per organization (1M Free, 25M Team, 250M Business; `core/plans.py`).
3. **Provider limits**: Anthropic 429 responses become `RateLimitedError` with the provider's `retry-after`; Gemini rate limits surface as errors. Google does not publish the free-tier limits for these models on its rate-limits page, which directs readers to AI Studio [E47].

## Refusal behaviour

A refusal (`stop_reason = refusal`) fails the run with code `refused` and the refusal category if the provider gives one. For Claude models with server-side fallback, a refusal by the primary model may be answered by the fallback model in the same call, recorded as a `model.fallback` event. The platform never retries a refused request with altered instructions.

## API key management

Keys are environment variables read by `core/config.py` into `SecretStr` fields — `ANTHROPIC_API_KEY`, `GEMINI_API_KEY` and the optional `GEMINI_BASE_URL` (documented, commented out, in `.env.example`). They are used only server-side by the API and worker; the web app has no `NEXT_PUBLIC_` variables and never sees them. The local `.env` file is git-ignored. Keys are not stored in the database and are not per-organization: one deployment uses one key per provider for all tenants.

> **Analysis — proposed future enhancements.** Per-organization keys ("bring your own key") would let customers carry their own provider contracts and data-use terms, which matters for the Gemini free tier, whose terms allow human review of content and exclude EEA, Swiss and UK users from unpaid services [E48]. Storing such keys would reuse the existing MultiFernet credential encryption (Chapter 23). Moving the platform keys into a secret manager or KMS is planned (Chapter 34).

## Cost considerations

The single measured Research Agent run on 2026-12-08 used 18,111 input and 4,716 output tokens on `gemini-3.6-flash`. At list prices that run would cost about **$0.031** on paid Gemini 3.6 Flash today, **$0.063** from 2027-01-01, **$0.167** on Claude Opus 5.5 and **$0.004** on Claude Haiku 5.5 [E43][E45]; it cost **$0** on the free tier. These are illustrations from one run, not benchmarks; token counts differ between tokenizers, so the cross-provider comparison holds the counts fixed for illustration only. Chapter 38 builds scenarios from these unit costs with explicit assumptions.

## Current implementation versus future improvements

Table: Provider layer — current versus possible

| Area | Current implementation | Possible improvement (proposed) |
| --- | --- | --- |
| Providers | Claude (SDK), Gemini (OpenAI-compatible) | Further providers behind the same interface |
| Selection | Per agent version, by model id | Cost-aware routing per task (Chapter 28) |
| Web access | Claude server tools only | Gemini grounding, or a platform-side fetch tool with the SSRF guard |
| Keys | One per provider per deployment, from environment | Per-organization keys; secret manager / KMS |
| Cost | Catalog list prices; Gemini at $0 | Provider-reported billing; paid-tier Gemini prices; cache and batch discounts |
| Retries | Anthropic SDK (2); Gemini 1 s / 3 s on 5xx | Circuit breaker; provider failover when an organization allows it |
| Caching | Stable prefix; cache tokens recorded | Explicit cache breakpoints on tool definitions and history |
