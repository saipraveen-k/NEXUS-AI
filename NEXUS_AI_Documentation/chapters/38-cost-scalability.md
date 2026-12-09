# Cost and Scalability Analysis

This chapter estimates what NEXUS AI's agent work costs in model fees and discusses how the system would scale. Model costs are computed from **measured token counts** and **official list prices**; every other figure is an explicit assumption, labelled as such. No load test exists, so scalability is discussed from the design, not from measurements.

## Assumptions

Table: Assumptions used in this chapter

| # | Assumption | Basis |
| --- | --- | --- |
| A-1 | A "research-type" run uses 18,111 input and 4,716 output tokens | Measured: Research Agent run, 2026-12-08, `gemini-3.6-flash` |
| A-2 | Token counts are held constant across models for comparison | Simplification — tokenizers differ; Anthropic's newer tokenizer produces about 30 % more tokens for the same text [E43] |
| A-3 | Standard list prices; no prompt caching, batch discounts or data-residency multipliers | Official pricing pages accessed 2026-12-08 [E43][E45] |
| A-4 | Gemini output prices include thinking tokens; the recorded output count is taken as the billed count | Google pricing note [E45]; not independently confirmed |
| A-5 | No web-search tool fees (the measured run used none) | Claude web search costs $10 per 1,000 searches [E43]; Gemini grounding $14 per 1,000 after a free monthly allowance [E45] |
| A-6 | Usage scenarios in the second table are illustrative | Author's assumption, not customer data |

## Cost per run

Cost = input tokens ÷ 1,000,000 × input price + output tokens ÷ 1,000,000 × output price.

Table: Model cost of the measured run (18,111 in / 4,716 out) at list prices

| Model | Input $/MTok | Output $/MTok | Cost per run |
| --- | --- | --- | --- |
| claude-fable-5-2 | 8.00 | 40.00 | $0.334 |
| claude-opus-5-5 | 4.00 | 20.00 | $0.167 |
| claude-sonnet-5-5 | 2.00 | 10.00 | $0.083 |
| gemini-4-hydrogen | 1.50 | 7.50 | $0.063 |
| gemini-3.6-flash (from 2027-01-01) | 1.50 | 7.50 | $0.063 |
| gemini-3.6-flash (through 2026-12-31) | 0.75 | 3.75 | $0.031 |
| gemini-3.5-flash-lite | 0.30 | 2.50 | $0.017 |
| claude-haiku-5-5 (prompt < 100k) | 0.10 | 0.50 | $0.004 |
| Any Gemini model, free tier | — | — | $0 (content may be used to improve Google's products [E45][E48]) |

Batch processing would halve these figures; US data residency for Claude multiplies them by 1.1 [E43]. Note the 80-fold spread between the cheapest and most expensive option for the same work.

## Illustrative monthly cost per organization

Table: Illustrative monthly model cost (assumption A-6: every run costs as much as the measured research run)

| Scenario | Runs per month | Haiku 5.5 | Gemini 3.6 Flash (2027) | Sonnet 5.5 | Opus 5.5 |
| --- | --- | --- | --- | --- | --- |
| Light: 5 tasks per working day | 110 | $0.46 | $6.88 | $9.17 | $18.34 |
| Medium: 20 tasks per working day | 440 | $1.83 | $27.52 | $36.69 | $73.38 |
| Heavy: 100 tasks per working day | 2,200 | $9.17 | $137.58 | $183.44 | $366.88 |

Many real tasks are smaller than a six-step research run (a single CRM lookup uses a fraction of the tokens), and some are larger (Supervisor delegation adds a child run per specialist). The table shows the order of magnitude, not a forecast.

> **Analysis.** Model choice dominates cost far more than volume within a small business: moving the medium scenario from Opus to Gemini Flash saves more than moving from heavy to light usage on Opus. The platform already supports per-agent model choice (Chapter 9), so routine agents can run on cheap models and only demanding tasks on expensive ones. The executive figures check and the exact finance tools reduce the need for the most capable models for numerical work.

## Cost controls in the code

Table: Mechanisms that bound model spend

| Control | Default | Scope |
| --- | --- | --- |
| `max_steps` | 10 (1–50) | Per run |
| `token_budget` | 200,000 (1,000–2,000,000) | Per run |
| `max_output_tokens` | 8,000 per model turn | Per turn |
| `timeout_seconds` | 180 (10–900) | Per run |
| Conversation history | Last 10 succeeded turns | Per follow-up |
| Tool output cap | 20,000 characters | Per tool call |
| Knowledge results | 6 passages × 1,500 characters | Per search |
| Task rate limit | 60 per hour | Per organization |
| Monthly token limit | 1M / 25M / 250M by plan | Per organization |

At the defaults, the worst case for a single run is bounded by the token budget: 200,000 tokens on Opus 5.5 at the measured input/output mix costs about $1.46; on Gemini Flash (2027 price) about $0.55.

## Scalability

### What scales well by design

- **API:** stateless containers; horizontal scaling behind a load balancer.
- **Workers:** independent processes claiming work with `SKIP LOCKED`; throughput grows with the number of processes, bounded by provider rate limits.
- **Tenancy:** adding organizations adds rows, not infrastructure; RLS policies use indexed `organization_id` predicates.
- **Knowledge search:** GIN-indexed full-text search scales to large numbers of sections per organization.

### Likely bottlenecks (to be confirmed)

Table: Expected bottlenecks and mitigations

| Bottleneck | Why | Mitigation (proposed) |
| --- | --- | --- |
| AI provider rate limits | Per-project request and token limits, especially on free tiers [E47] | Paid tiers, per-organization keys, request queuing per provider |
| Timeline polling | Each open Command Center polls every 1.5 s | Server-sent events |
| `run_events` and `tool_calls` growth | Insert-heavy, never deleted | Partitioning by month, archiving |
| Single PostgreSQL primary | All reads and writes | Read replicas for reporting pages; connection pooling (PgBouncer in transaction mode is compatible with `SET LOCAL`) |
| Inbound polling | One provider call per inbound workflow every 120 s | Push subscriptions (Gmail watch, Graph subscriptions, Slack Events API) at larger scale |
| Single Redis | Rate limits only | Managed Redis with replication |

## What is not known

The following cannot be stated without measurement and are therefore **not** estimated: requests per second the API can serve, tasks per hour per worker, database size per organization per year, hosting cost per organization, and latency percentiles. A load test with realistic task mixes (Chapter 35) is the prerequisite for any such figure.
