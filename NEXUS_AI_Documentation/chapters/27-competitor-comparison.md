# Competitor Comparison

This chapter compares NEXUS AI with eight products that a small or mid-sized business might consider for AI agents or automation: Salesforce Agentforce, HubSpot Breeze, Microsoft Copilot Studio / Microsoft 365 Copilot, Zapier, Make, n8n, CrewAI and LangGraph / LangChain. All facts about other products come from their public documentation and pricing pages as accessed on 2026-12-08; where a fact was confirmed only through search-engine summaries, the reference is flagged in the bibliography. The comparison is of **documented** capabilities: "not documented" means the reviewed documentation did not describe it, not that the feature is absent.

> **Analysis.** NEXUS AI is a pre-production system without customers. The comparison below sets its *design* against shipping commercial products with years of development, large integration catalogues and enterprise support. It shows where the design is distinctive; it does not suggest that NEXUS AI is today a substitute for these products at scale.

## Three groups of products

> **External evidence.** The eight products fall into three groups [E1–E42]:
> 1. **Agents inside a business suite** — Salesforce Agentforce 360 (generally available since 14 October 2025 [E2]), HubSpot Breeze agents [E9][E10], Microsoft 365 Copilot, Copilot Studio and Agent 365 [E14][E16][E17].
> 2. **Hosted workflow automation with an AI step** — Zapier, where agents now live "inside a single AI step in the Zap editor" [E23], and Make's AI Agents in its visual scenario builder [E26].
> 3. **Frameworks and source you run yourself** — n8n (fair-code, Sustainable Use License limiting use to "internal business purposes" [E31]), CrewAI and LangGraph (MIT-licensed Python frameworks with commercial platforms, CrewAI AMP and LangSmith [E34][E38][E39][E42]).

NEXUS AI sits between groups 1 and 3: a complete, self-hostable application with business modules (like group 1) whose source is under the organization's control (like group 3).

## Capability comparison

Table: What each product is and where it runs

| Product | Type | Agent capability | Hosting and tenancy |
| --- | --- | --- | --- |
| Salesforce Agentforce | Proprietary SaaS (CRM) | Standard agent templates; actions billed per use | SaaS only; residency not verified [E1–E8] |
| HubSpot Breeze | Proprietary SaaS (CRM) | Named agents (Customer, Prospecting, Data, Content…) plus agent builder | SaaS only; AI sub-processors by region [E9–E13] |
| Microsoft Copilot Studio / 365 Copilot | Proprietary SaaS | Agents and agent flows over Power Platform connectors; model picker | SaaS; tenant geography, EU Data Boundary, logical tenant isolation [E14–E21] |
| Zapier | Proprietary SaaS | AI step with tool picker | Cloud only [E22][E23] |
| Make | Proprietary SaaS | AI Agents in scenario builder with reasoning panel | Cloud only [E25][E26] |
| n8n | Fair-code | AI Agent node with tool sub-nodes | Self-hostable; projects; licence limited to internal use [E31–E33] |
| CrewAI | MIT framework + AMP | Crews (multi-agent) and Flows; memory | Library anywhere; AMP cloud / VPC / on-premises [E34–E38] |
| LangGraph / LangChain | MIT framework + LangSmith | Durable execution, checkpoints, memory | Library anywhere; LangSmith self-hosted is Enterprise-only [E39–E42] |
| **NEXUS AI** | Private codebase; no licence file yet | Ten specialist agents, Supervisor delegation, workflows | Self-hosted (Docker); **multi-tenant with PostgreSQL RLS** |

## Human approval: everyone has it, binding is the difference

Table: How a human approves an agent action

| Product | Approval mechanism | Bound to exact content? |
| --- | --- | --- |
| Microsoft Copilot Studio | Multistage approvals (in preview): manual and AI stages, conditions [E14] | Not documented |
| Zapier | "Request approval" step; reviewers can **edit** the output; AI step approval off by default [E23][E24] | No — reviewer may change content |
| n8n | Tool-call review shows the tool and parameters; on approval runs "with the AI-specified input" [E33] | Not documented |
| LangGraph | `interrupt()` pauses a thread; resume can supply new values [E40] | No — tied to thread; arguments can be overridden |
| LangChain middleware | Approve, edit, reject or respond per tool call [E41] | No — edit changes arguments after review |
| CrewAI AMP | Resume with `execution_id`, `task_id`, `is_approve` [E37] | Tied to execution, not content |
| Make | "Add manual approvals" [E26] | Not documented |
| Salesforce | Trust Layer: zero retention, audit trail, masking logs [E6] | Not an approval primitive |
| HubSpot | Agents work "within the guardrails you set" [E9] | Not documented |
| **NEXUS AI** | Level 2 always, Level 1 by policy; admin decides; expiry; executed as approver, once | **Yes — SHA-256 of canonical payload, checked at approval and enforced in the database** |

> **Analysis.** The two "edit before approve" designs (Zapier, LangChain) are the strongest counter-argument to strict binding: a human may legitimately want to correct the agent's draft. In a payload-bound design that is handled by treating the edit as a **new** payload with a new hash, approved in its own right. NEXUS AI does not yet offer in-place editing of a pending action — a reviewer must reject and ask again — which is a usability gap (Chapter 40).

## Pricing

> **External evidence.** Each product bills in a different unit; none of the official pages shows an effective date (accessed 2026-12-08).

Table: Public list prices and billing units

| Product | Public list price (USD unless noted) | Billing unit |
| --- | --- | --- |
| Salesforce Agentforce | Flex Credits $500 per 100,000 (a standard action = 20 credits = $0.10); $2 per conversation; add-ons $150/user/month; Agentforce User License $5/user/month [E1] | Credits, conversations or seats |
| HubSpot Breeze | $0.01 per credit; Customer agent $0.50 per resolution; Prospecting $1.00 per lead; Content $10 per piece [E10][E11] | Credits per outcome |
| Microsoft Copilot Studio | $200 per 25,000 Copilot Credits per month; Microsoft 365 Copilot shown at $30.00 [E20] | Credits |
| Zapier | Free; Pro $19.99/month billed annually (750 tasks); Team from $69/month annually [E22] | Tasks (AI steps at 1×, 3× or 5×) |
| Make | Free 1,000 credits/month; paid tiers — official USD prices not readable; third-party figures conflict [E25–E30] | Credits |
| n8n | Starter €20/month, Pro €50/month (cloud, annual); Business €667/month (self-hosted) [E32] | Executions |
| CrewAI | Basic free (50 executions/month); Enterprise custom [E38] | Executions |
| LangSmith | Developer $0; Plus $39/seat/month; Enterprise custom [E42] | Seats, traces, compute units |
| **NEXUS AI** | No price exists; plans are technical limits only (Chapter 21). Pricing hypotheses in Chapter 36 | — |

Two trends matter for NEXUS AI's business model: HubSpot moved to **paying per completed outcome** [E11], and Zapier bills AI steps in its ordinary task currency [E23]. Both point towards metering completed actions — which an approval gateway naturally counts.

## Where NEXUS AI is stronger

1. **Governance by construction.** Payload-bound approvals, a deterministic policy engine and database-enforced rules (Chapters 11, 22).
2. **Multi-tenancy for builders.** None of the frameworks documents tenant isolation for the end customers of a product built on them; NEXUS AI implements it with RLS on 35 tables.
3. **Exact business data for agents.** Integer money, per-currency totals, figures checks (Chapters 17, 20).
4. **Self-hosting and data control.** The whole stack runs on the organization's own infrastructure; only model calls leave it.
5. **Transparency.** Every model turn and tool call is visible in the Command Center.

## Where NEXUS AI is weaker

1. **Integrations.** Six integrations against thousands of connectors in Zapier, Make, n8n or Power Platform.
2. **Maturity and scale.** No production deployment, no customers, no load testing, no certifications; the competitors operate at very large scale with support organisations.
3. **Builder experience.** A form-based workflow builder versus visual canvases in Make, n8n and Copilot Studio.
4. **CRM depth.** Far simpler than Salesforce or HubSpot (no custom objects, sequences, forecasting).
5. **Model choice.** Two providers (Anthropic, Google); several competitors offer broader model pickers.
6. **Semantic search, voice, mobile apps.** Not implemented.

## Positioning in one sentence

> **Analysis.** For a small business that wants AI agents to *prepare* real work across sales, finance, marketing and customer service — while a person approves every external action and the data stays under its control — NEXUS AI's design offers a combination that the reviewed products do not document together. Whether that combination is worth paying for is a market question this book cannot answer; Chapter 37 proposes how to test it.
