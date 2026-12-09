# Model API Pricing: Anthropic Claude and Google Gemini (as of 2026-12-08)

All prices are USD per million tokens (MTok) unless stated otherwise. All URLs were accessed on 2026-12-08.

Source URLs:
- Anthropic pricing: https://platform.claude.com/docs/en/about-claude/pricing
- Anthropic models overview: https://platform.claude.com/docs/en/about-claude/models/overview (served as /docs/en/models/overview)
- Gemini pricing: https://ai.google.dev/gemini-api/docs/pricing (301 redirect to https://aistudio.google.com/docs/pricing)
- Gemini models: https://ai.google.dev/gemini-api/docs/models (301 redirect to https://aistudio.google.com/docs/models)
- Gemini rate limits: https://ai.google.dev/gemini-api/docs/rate-limits (301 redirect to https://aistudio.google.com/docs/rate-limits)
- Gemini API terms: https://ai.google.dev/gemini-api/terms (301 redirect to https://aistudio.google.com/docs/terms)

Method note: the Google pages were read through a summarizing fetch tool, and the tool would not quote them word for word. The figures below are the tool's restatement of the page. The three focal Gemini models were checked in a second, targeted fetch, and both fetches gave the same numbers. The Anthropic pricing and models pages came back as full page text, so those figures are exact transcriptions.

## Anthropic: current models, IDs, token prices, caching, batch, tools, long context

### Takeaway
Anthropic's docs list the four catalog IDs exactly as NEXUS AI uses them (`claude-fable-5-2`, `claude-opus-5-5`, `claude-sonnet-5-5`, `claude-haiku-5-5`) as the current "Latest models". The prices are $8/$40 (Fable 5.2), $4/$20 (Opus 5.5) and $2/$10 (Sonnet 5.5). Haiku 5.5 has two price levels: $0.10/$0.50 for prompts up to 100,000 tokens and $0.50/$2.50 above that. Batch is 50% off. Web search costs $10 per 1,000 searches, and web fetch has no extra charge.

### Cited Findings
**Model names and IDs**
- The "Latest models" are Claude Fable 5.2, Claude Opus 5.5, Claude Sonnet 5.5 and Claude Haiku 5.5. Their Claude API IDs and aliases are `claude-fable-5-2`, `claude-opus-5-5`, `claude-sonnet-5-5` and `claude-haiku-5-5`. All four have a 1M-token context window and 128K max output. — [Anthropic Models overview](https://platform.claude.com/docs/en/about-claude/models/overview)
- Anthropic recommends Opus 5.5 "for most workloads". It positions Fable 5.2 for "demanding reasoning and long-horizon agentic work". — [Anthropic Models overview](https://platform.claude.com/docs/en/about-claude/models/overview)
- Retirement commitments: Fable 5.2 not sooner than 2027-11-09, Opus 5.5 not sooner than 2027-09-22, Sonnet 5.5 not sooner than 2027-09-28, Haiku 5.5 not sooner than 2027-10-07. — [Anthropic Models overview](https://platform.claude.com/docs/en/about-claude/models/overview)

**Base token prices (standard, per MTok)**

| Model (API ID) | Input | 5m cache write | 1h cache write | Cache hit/refresh | Output |
|---|---|---|---|---|---|
| Claude Fable 5.2 (`claude-fable-5-2`) | $8 | $10 | $16 | $0.20 (0.025x) | $40 |
| Claude Opus 5.5 (`claude-opus-5-5`) | $4 | $5 | $8 | $0.20 (0.05x) | $20 |
| Claude Sonnet 5.5 (`claude-sonnet-5-5`) | $2 | $2.50 | $4 | $0.10 (0.05x) | $10 |
| Claude Haiku 5.5 (`claude-haiku-5-5`), prompts up to 100,000 tokens | $0.10 | $0.125 | $0.20 | $0.01 | $0.50 |
| Claude Haiku 5.5, prompts over 100,000 tokens | $0.50 | $0.625 | $1 | $0.05 | $2.50 |

— [Anthropic Pricing](https://platform.claude.com/docs/en/about-claude/pricing)

**Prompt caching**
- Cache multipliers: a 5-minute write costs 1.25x base input, a 1-hour write costs 2x, and a cache read costs "0.1x base input price on most models". Exceptions: Fable 5.2 is 0.025x, and Opus 5.5 and Sonnet 5.5 are 0.05x. The multipliers stack with the batch discount and data residency. — [Anthropic Pricing](https://platform.claude.com/docs/en/about-claude/pricing)

**Batch**
- "The Batch API allows asynchronous processing of large volumes of requests with a 50 percent discount on both input and output tokens." Batch prices: Fable 5.2 $4/$20, Opus 5.5 $2/$10, Sonnet 5.5 $1/$5, Haiku 5.5 $0.05/$0.25 (up to 100k) or $0.25/$1.25 (over 100k). — [Anthropic Pricing](https://platform.claude.com/docs/en/about-claude/pricing)

**Long context**
- Claude 4.6 and later models (except Haiku 5.5) get the full 1M context "at standard pricing" (a 900k-token request is billed at the same per-token rate as a 9k-token request). Haiku 5.5 is priced by prompt length. A prompt over 100,000 tokens, with cache reads and writes counted, pays the higher prices for the whole request. — [Anthropic Pricing](https://platform.claude.com/docs/en/about-claude/pricing)

**Other modifiers**
- Data residency: `inference_geo: "us"` adds a 1.1x multiplier to all token categories on Claude 4.6 and later models. — [Anthropic Pricing](https://platform.claude.com/docs/en/about-claude/pricing)
- Fast mode prices: Fable 5.2 $16/$80 and Opus 5.5 $8/$40. Fast mode is not available with Batch. — [Anthropic Pricing](https://platform.claude.com/docs/en/about-claude/pricing)
- Tool use adds a system prompt of 286 tokens for Opus 5.5, Sonnet 5.5 and Haiku 5.5 (tool_choice auto or none). These tokens are billed as input. — [Anthropic Pricing](https://platform.claude.com/docs/en/about-claude/pricing)
- Claude 4.7 and later models use a newer tokenizer that "produces approximately 30% more tokens for the same text". — [Anthropic Pricing](https://platform.claude.com/docs/en/about-claude/pricing)
- "The Claude API has no free tier or self-serve trial". The minimum credit purchase is $5. — [Anthropic Pricing](https://platform.claude.com/docs/en/about-claude/pricing)

**Server tools**
- Web search: "$10 USD per 1,000 searches, plus standard token costs for search-generated content". Each search counts once, and a search that fails with an error is not billed. — [Anthropic Pricing](https://platform.claude.com/docs/en/about-claude/pricing)
- Web fetch: "no additional charges beyond standard token costs". The page gives typical sizes as about 2,500 tokens for a 10 kB page and about 25,000 tokens for a 100 kB docs page. — [Anthropic Pricing](https://platform.claude.com/docs/en/about-claude/pricing)
- Code execution is free when used with `web_search_20260209`+ or `web_fetch_20260209`+. Otherwise each organization gets 1,550 free hours a month, then $0.05 per container-hour. — [Anthropic Pricing](https://platform.claude.com/docs/en/about-claude/pricing)

### Inferences
- The four model IDs in the NEXUS AI catalog match Anthropic's current published IDs exactly, so no renaming is needed.
- Opus 5.5 is half the price of Fable 5.2 on both input and output. Sonnet 5.5 is half the price of Opus 5.5.

### Gaps
- None for the requested Anthropic items. The claude.com/pricing marketing page was not fetched separately. The docs page refers to it as the "most current" source, but every figure above comes from the docs pricing page.

## Google Gemini API: current models, paid-tier prices, free tier, data use, grounding, caching

### Takeaway
Google lists `gemini-4-hydrogen` and `gemini-3.6-flash` as current models. The third NEXUS AI catalog model, `gemini-3.5-flash-lite` (taken from `apps/api/app/ai/catalog.py`), is also listed as Stable. Paid Standard prices:

| Model | Input | Output | Note |
|---|---|---|---|
| Gemini 4 Hydrogen | $1.50 | $7.50 | |
| Gemini 3.6 Flash | $0.75 | $3.75 | Doubles to $1.50/$7.50 on 2027-01-01 |
| Gemini 3.5 Flash-Lite | $0.30 | $2.50 | |

All three have a free tier, and Google may use free-tier content to improve its products. Paid-tier content is not used for that. Grounding with Google Search is paid-tier only: 5,000 free requests a month shared across Gemini 3 and newer models, then $14 per 1,000.

### Cited Findings
**Model names and IDs**
- Gemini 4 Hydrogen (`gemini-4-hydrogen`) is recommended for new projects. Gemini 3.6 Flash (`gemini-3.6-flash`) is Stable. Gemini 3.5 Flash-Lite (`gemini-3.5-flash-lite`) is Stable and is also recommended for new projects. Gemini 3.8 Flash (`gemini-3.8-flash`) is Stable. The other Gemini 4 models are Carbon (`gemini-4-carbon`) and Neon (`gemini-4-neon`). Gemini 4 Argon is deprecated and reroutes to Carbon after 2026-12-15. — [Gemini Models](https://aistudio.google.com/docs/models)
- Legacy models: Gemini 2.5 Flash is deprecated and routes to `gemini-3.5-flash-lite`, and Gemini 2.5 Pro routes to `gemini-3.8-flash`. — [Gemini Models](https://aistudio.google.com/docs/models)

**Paid-tier token prices (per MTok, text)**

| Model (ID) | Tier | Input | Output (incl. thinking) | Context caching | Cache storage |
|---|---|---|---|---|---|
| Gemini 4 Hydrogen (`gemini-4-hydrogen`) | Standard | $1.50 | $7.50 | $0.075 | not listed |
| Gemini 4 Hydrogen | Batch/Flex | $0.75 | $3.75 | $0.0375 | not listed |
| Gemini 4 Hydrogen | Priority | $2.70 | $13.50 | $0.135 | not listed |
| Gemini 3.6 Flash (`gemini-3.6-flash`) | Standard, through 2026-12-31 | $0.75 | $3.75 | $0.075 | $0.50 / MTok / hour |
| Gemini 3.6 Flash | Standard, from 2027-01-01 | $1.50 | $7.50 | $0.15 | $1.00 / MTok / hour |
| Gemini 3.6 Flash | Batch/Flex, through 2026 | $0.375 | $1.875 | $0.0375 | $0.50 / MTok / hour |
| Gemini 3.5 Flash-Lite (`gemini-3.5-flash-lite`) | Standard | $0.30 (text/image/video/audio) | $2.50 | $0.03 | $1.00 / MTok / hour |
| Gemini 3.5 Flash-Lite | Batch | $0.15 | $1.25 | n/a | n/a |
| Gemini 3.8 Flash (`gemini-3.8-flash`) (for reference) | Standard | Same as 3.6 Flash, including the 2027 doubling | | | |

— [Gemini Pricing](https://aistudio.google.com/docs/pricing)

- None of the three focal models has a ">200k tokens" price threshold. Gemini 3.1 Pro Preview does have one: $2.00/$12.00 up to 200k tokens and $4.00/$18.00 above. — [Gemini Pricing](https://aistudio.google.com/docs/pricing)
- Other prices on the page: Gemini 4 Carbon $4.00/$20.00 and Gemini 4 Neon $3.00/$15.00, neither with a free tier. Gemini 4 Hydrogen also has an invite-only "Contributor Tier" at $0.75/$3.75, and on that tier content is used to improve products. — [Gemini Pricing](https://aistudio.google.com/docs/pricing)

**Free tier and data use**
- Hydrogen, 3.6 Flash and 3.5 Flash-Lite are all "Free of charge" for input and output on the free tier. Carbon, Neon and 3.1 Pro Preview are "Not available" on the free tier. Batch has no free tier. — [Gemini Pricing](https://aistudio.google.com/docs/pricing)
- "Used to improve our products" is Yes for the free tier and No for the paid tier on every model. — [Gemini Pricing](https://aistudio.google.com/docs/pricing)
- The terms say that for Unpaid Services, Google uses content "to provide, improve, and develop Google products and services and machine learning technologies". They also say "human reviewers may read, annotate, and process your API input and output". They warn: "Do not submit sensitive, confidential, or personal information to the Unpaid Services." — [Gemini API Terms](https://aistudio.google.com/docs/terms) (effective date 2026-03-23)
- For Paid Services, Google says it doesn't use prompts or responses "to improve our products". It logs them "for a limited period of time" for abuse detection, safety and legal purposes. — [Gemini API Terms](https://aistudio.google.com/docs/terms)
- Region rule: API clients offered to users in the EEA, Switzerland or the UK must use Paid Services only. — [Gemini API Terms](https://aistudio.google.com/docs/terms)

**Grounding with Google Search**
- The free tier shows "Not available" for Hydrogen, 3.6 Flash, 3.8 Flash and 3.5 Flash-Lite, with the footnote "Can be tested in Google AI Studio". — [Gemini Pricing](https://aistudio.google.com/docs/pricing)
- Paid tier, Gemini 3 and newer: "5,000 free search requests per month (shared across all Gemini 3 and newer models)", then $14 per 1,000 requests. The default cap is 1,500 requests a day per project, resetting at midnight Pacific. With dynamic retrieval, only requests that return at least one grounding URL are charged. — [Gemini Pricing](https://aistudio.google.com/docs/pricing)
- Gemini 2.5 models (for contrast): the free tier gets 500 RPD. The paid tier gets 1,500 RPD free, then $35 per 1,000 grounded prompts. — [Gemini Pricing](https://aistudio.google.com/docs/pricing)
- Grounding row inconsistency: the first broad fetch summarized 3.6 Flash Standard grounding as "Not available". A targeted re-fetch of that row showed the "Not available" applies only to the free-tier column, and the paid column lists the standard Gemini 3+ grounding price. The targeted reading is used here. — [Gemini Pricing](https://aistudio.google.com/docs/pricing)

**Free-tier rate limits (RPM / TPM / RPD)**
- The rate-limits docs page has no free-tier RPM, TPM or RPD values for `gemini-4-hydrogen`, `gemini-3.6-flash`, `gemini-3.8-flash` or `gemini-3.5-flash-lite`. It says rate limits "can be viewed in Google AI Studio". Those models appear on the page only in the Batch enqueued-token tables for paid Tiers 1–3. — [Gemini Rate limits](https://aistudio.google.com/docs/rate-limits)
- The page does publish free-tier limits for a few other models. Examples: Gemini Decision 1 at 200 RPM, 50,000 TPM and 10,000 RPD; Gemini 4 Live at 65,000 TPM with RPM and RPD "Not set". — [Gemini Rate limits](https://aistudio.google.com/docs/rate-limits)

### Inferences
- The Gemini 3.6 Flash price in the book needs a date. For any reader after 2026-12-31, its prices double to match Gemini 4 Hydrogen.
- Free-tier rate limits are only visible per account inside AI Studio, so the book should not print fixed RPM/TPM/RPD numbers for these models. It should send readers to AI Studio instead.
- Gemini output prices include thinking tokens. A measured "output" count from the Gemini API should be checked to confirm it includes thinking tokens before applying these rates.

### Gaps
- **Free-tier RPM/TPM/RPD for Hydrogen, 3.6 Flash and 3.5 Flash-Lite:** not published on the docs page. The AI Studio rate-limit dashboard (https://aistudio.google.com/rate-limit) redirects to Google sign-in and could not be fetched. No third-party figures were used.
- **Context-cache storage price for Gemini 4 Hydrogen:** the pricing page shows none ("not listed").
- **Verbatim cell text from the Gemini pages:** not available, because the fetch tool would only summarize them (see the method note at the top).
- **Last ~15,000 characters of the Gemini pricing page:** the first section-by-section pass did not cover them. A later pass over that tail returned the grounding, data-use and batch notes cited above.

## Worked cost: 18,111 input + 4,716 output tokens

### Takeaway
At standard published prices, one run of 18,111 input and 4,716 output tokens costs:

| Model | Cost |
|---|---|
| Fable 5.2 | about $0.334 |
| Opus 5.5 | about $0.167 |
| Sonnet 5.5 | about $0.083 |
| Gemini 4 Hydrogen | about $0.063 |
| Gemini 3.6 Flash (2026 price) | about $0.031 |
| Gemini 3.5 Flash-Lite | about $0.017 |
| Haiku 5.5 | about $0.004 |

These figures assume no caching, no batch, no tool fees and global routing.

### Cited Findings
Formula: cost = (input tokens / 1,000,000) x input price + (output tokens / 1,000,000) x output price. The prices come from [Anthropic Pricing](https://platform.claude.com/docs/en/about-claude/pricing) and [Gemini Pricing](https://aistudio.google.com/docs/pricing).

| Model | Input calc | Output calc | Total (USD) |
|---|---|---|---|
| claude-fable-5-2 ($8 / $40) | 0.018111 x 8 = 0.144888 | 0.004716 x 40 = 0.188640 | **0.333528** |
| claude-opus-5-5 ($4 / $20) | 0.018111 x 4 = 0.072444 | 0.004716 x 20 = 0.094320 | **0.166764** |
| claude-sonnet-5-5 ($2 / $10) | 0.018111 x 2 = 0.036222 | 0.004716 x 10 = 0.047160 | **0.083382** |
| claude-haiku-5-5 ($0.10 / $0.50; prompt under 100k) | 0.018111 x 0.10 = 0.0018111 | 0.004716 x 0.50 = 0.002358 | **0.0041691** |
| gemini-4-hydrogen ($1.50 / $7.50) | 0.018111 x 1.50 = 0.0271665 | 0.004716 x 7.50 = 0.035370 | **0.0625365** |
| gemini-3.6-flash, through 2026-12-31 ($0.75 / $3.75) | 0.018111 x 0.75 = 0.01358325 | 0.004716 x 3.75 = 0.017685 | **0.03126825** |
| gemini-3.6-flash, from 2027-01-01 ($1.50 / $7.50) | 0.0271665 | 0.035370 | **0.0625365** |
| gemini-3.5-flash-lite ($0.30 / $2.50) | 0.018111 x 0.30 = 0.0054333 | 0.004716 x 2.50 = 0.011790 | **0.0172233** |

Variants:
- **Batch (50% off):** every total above halves. For example, Opus 5.5 is $0.083382, Hydrogen is $0.03126825 and 3.6 Flash (2026) is $0.015634125.
- **US data residency (Claude only):** multiply by 1.1. For example, Opus 5.5 is 0.166764 x 1.1 = $0.1834404.
- **Gemini free tier:** $0 for all three Gemini models, but content may be used to improve Google products.

### Inferences
- Opus 5.5 costs about 2.7x Gemini 4 Hydrogen and about 5.3x Gemini 3.6 Flash (2026 price) for this run. Haiku 5.5 is the cheapest model listed.
- Token counts are tokenizer-specific. The 18,111 / 4,716 figures were measured on one provider, and the same text would tokenize differently on the other. Anthropic notes that its Claude 4.7+ tokenizer produces about 30% more tokens than its older one. The cross-provider comparison is therefore an illustration that holds token counts fixed, not a like-for-like cost.

### Gaps
- Which provider and model produced the measured 18,111 / 4,716 counts is not stated in the brief. It affects how fair the cross-model comparison is.
