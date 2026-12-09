# SaaS Business Model

NEXUS AI has no customers, no revenue and no published price. This chapter does not report a business; it sets out **hypotheses** for one, grounded in what the code already supports (plans and limits), in the measured cost of agent runs, and in how comparable products charge. Every price below is a hypothesis to be tested, not a plan or a forecast.

> **Analysis.** The statements in this chapter are the author's proposals. They are labelled as hypotheses (H-1, H-2, …) so they can be tested and rejected. No market sizing, revenue projection or customer count is given, because none can be supported by evidence today.

## What the product already supports

Table: Commercial mechanisms in the code

| Mechanism | Implementation | Commercial use |
| --- | --- | --- |
| Plans | `free`, `team`, `business` with limits on members, agents, workflows, documents and monthly tokens (Chapter 21) | Tiered subscription |
| Real-time usage | Counts of real rows and recorded tokens per calendar month | Usage display, limits, overage |
| Usage records with estimated cost | `usage_records` per model call, priced from the catalog | Cost tracking, margin control |
| Approvals as countable outcomes | Every executed Level 2 action is a row with status `executed` | Outcome-based pricing |
| Multi-tenancy | Organizations isolated by RLS | One deployment, many customers |
| Self-hosting | Docker images | Private-deployment licence |
| Missing | Payment provider, invoices to customers, self-service plan changes | Required before charging |

## Hypotheses

**H-1 — Who pays.** Small businesses with roughly 2–50 people that already use email, a calendar and a spreadsheet or light CRM, and whose owner-manager handles sales, finance and customer follow-up personally. The pain is fragmented tools and time (Chapter 2); the willingness to pay is for *prepared work*, not for "AI".

**H-2 — Pricing unit.** A per-organization subscription by tier, with included model usage, is easier to understand than per-token pricing. Competitors use many units — credits, conversations, tasks, executions, seats [E1][E10][E20][E22][E32] — and the trend is towards paying for **completed outcomes** [E11]. NEXUS AI's approved-and-executed actions are a natural outcome unit, but outcome pricing could discourage approvals; a subscription with fair-use limits is the safer starting point.

**H-3 — Tiers.** The existing plan limits map onto three offers:

Table: Illustrative tiers (hypothesis; no price has been decided)

| Tier | Plan limits in code | Intended customer | Hypothetical monthly price |
| --- | --- | --- | --- |
| Free | 5 members, 10 agents, 10 workflows, 100 documents, 1M tokens | Trial, solo founders | $0 |
| Team | 50 members, 100 agents, 200 workflows, 5,000 documents, 25M tokens | Small teams | To be tested in a range of roughly $49–$149 |
| Business | 500 members, 1,000 agents, 2,000 workflows, 50,000 documents, 250M tokens | Growing firms, agencies | To be tested in a range of roughly $299–$799 |
| Private deployment | Unlimited by plan; customer's own infrastructure and AI keys | Firms with data-control requirements | Annual licence plus support |

The price ranges are anchors for interviews, chosen to sit near comparable automation and CRM add-on prices (Zapier Team from $69/month billed annually [E22]; HubSpot and Microsoft charge for AI by credits [E10][E20]). They are not validated.

**H-4 — Bring your own key.** Offering the option to use the customer's own Anthropic or Google key removes model cost from NEXUS AI's margin and suits privacy-conscious customers; the code already reads keys from configuration, but per-organization keys are **not implemented**.

## Unit economics: model cost

The one cost that can be computed today is the model cost of agent runs, from measured token counts and official list prices (Chapter 38 details the method and caveats).

> **Internal evidence.** The recorded Research Agent run on 2026-12-08 used **18,111 input and 4,716 output tokens** on `gemini-3.6-flash`; across the five successful demo tasks the input share of tokens was about 80 %.

> **External evidence.** List prices accessed 2026-12-08 [E43][E45]: `gemini-3.6-flash` $0.75 / $3.75 per million input / output tokens through 2026-12-31, rising to $1.50 / $7.50 from 2027-01-01; `claude-sonnet-5-5` $2 / $10; `claude-opus-5-5` $4 / $20; `claude-haiku-5-5` $0.10 / $0.50.

Table: Model cost if a plan's entire monthly token allowance were used (79 % input / 21 % output, list prices, no caching)

| Model | Cost per 1M tokens | Free (1M) | Team (25M) | Business (250M) |
| --- | --- | --- | --- | --- |
| claude-haiku-5-5 | $0.18 | $0.18 | $4.57 | $45.66 |
| gemini-3.5-flash-lite | $0.75 | $0.75 | $18.86 | $188.63 |
| gemini-3.6-flash (2026 price) | $1.37 | $1.37 | $34.24 | $342.45 |
| gemini-3.6-flash (from 2027) / gemini-4-hydrogen | $2.74 | $2.74 | $68.49 | $684.90 |
| claude-sonnet-5-5 | $3.65 | $3.65 | $91.32 | $913.19 |
| claude-opus-5-5 | $7.31 | $7.31 | $182.64 | $1,826.39 |

> **Analysis.** Two conclusions follow. First, the **current token limits are generous** relative to the hypothetical prices: a Business organization using its full 250M tokens on Claude Opus would cost about $1,826 in model fees alone, more than the top of the hypothetical price range. Either limits must be lowered, model choice restricted per tier, or bring-your-own-key offered. Second, on efficient models the model cost per useful run is a few cents (about $0.03–$0.06 for the measured research run on Gemini Flash), small next to the value of a prepared sales email or receivables summary — consistent with the observation that model costs are small next to platform fees [E1–E42].

## Other costs

Hosting (managed PostgreSQL, Redis, containers, web hosting), email delivery, monitoring, support and security work are real costs that this book does not estimate, because no deployment exists and prices depend on provider and region. Chapter 38 lists the cost drivers so that they can be estimated once a hosting choice is made.

## Risks to the model

- **Provider price changes** — Gemini 3.6 Flash doubles on 2027-01-01 [E45]; margins depend on vendors' pricing.
- **Free-tier data terms** — the Gemini free tier may use content to improve Google's products and must not be used for customers in the EEA, Switzerland or the UK [E48]; a commercial service needs paid tiers.
- **Competition from suites** — Microsoft, Salesforce and HubSpot bundle agents with tools customers already pay for (Chapter 27).
- **Trust and liability** — businesses may hesitate to let software prepare customer communications; the approval gateway is the answer, but it must be explained.

## Status

Table: Business-model readiness

| Element | Status |
| --- | --- |
| Plans and enforced limits | Implemented and verified |
| Usage and cost tracking | Implemented and verified |
| Payment provider, invoicing, self-service upgrades | Not implemented |
| Per-organization AI keys | Not implemented |
| Prices | Hypotheses only — not validated |
| Customers, revenue | None |
