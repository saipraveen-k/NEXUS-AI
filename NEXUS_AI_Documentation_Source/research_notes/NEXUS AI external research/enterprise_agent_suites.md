# Enterprise Agent Suites: Salesforce Agentforce, HubSpot Breeze, Microsoft Copilot Studio / Microsoft 365 Copilot

All URLs accessed 2026-12-08 unless noted. "Fetched" = page fetched and read directly. "Search" = the fact comes from a web-search result summary or snippet, not a full-page read, so it is lower confidence. Items older than 12 months (before 2025-12-08) are labelled with their date.

## Q1. What each product is and which prebuilt agents it ships

### Takeaway
Salesforce sells Agentforce (branded "Agentforce 360" since Oct 2025) as a platform with standard agent templates: Service Agent, SDR, Employee Agent, Sales Coach and Agentforce for Setup. HubSpot ships named Breeze agents (Customer, Prospecting, Data, Content, Nurture, Revenue, Knowledge base) plus Breeze Assistant and an agent builder. Microsoft ships first-party Microsoft 365 Copilot agents (Researcher, Analyst), Copilot Studio for building custom agents and agent flows, and Agent 365 for governing agents.

### Cited Findings
**Salesforce Agentforce**
- Agentforce 360 reached general availability on 2025-10-14 at Dreamforce 2025 (**older than 12 months**) — [Salesforce press release, 2025-10-14](https://www.salesforce.com/news/press-releases/2025/10/14/agentic-enterprise-announcement/) (search)
- The current pricing page lists $0 "Salesforce Foundations", which includes Agentforce Builder, Prompt Builder, Agent Script, Agentforce Coworker and Agentforce Vibes. The page names actions (e.g. "Answer Question with Knowledge", "Customer Record Update") but no prebuilt agents — [Agentforce pricing](https://www.salesforce.com/agentforce/pricing/) (fetched)
- Standard agent types described by Salesforce Trailhead:
  - Agentforce Service Agent: personalized customer interactions, common answers and an escalation path to humans.
  - Agentforce Sales Development Rep (SDR): keeps leads engaged around the clock and handles questions and objections.
  - Agentforce Employee Agent: an internal-staff template with a library of topics and actions.
  - Sales Coach: role-play practice for sellers.
  - Agentforce for Setup: help with documentation and org customization.
  - Trailhead says the standard agents an org sees depend on its licenses.
  — [Trailhead: Get to know Agentforce functionality](https://trailhead.salesforce.com/content/learn/modules/introduction-to-agentforce/get-to-know-agentforce-functionality); [Trailhead: Agentforce for Employees](https://trailhead.salesforce.com/content/learn/modules/agentforce-for-employees-quick-look/get-started-with-agentforce-for-employees) (search)
- Agentforce Voice (phone interactions) was announced at Dreamforce 2025 (**Oct 2025, older than 12 months**). It appears as a billable item on the current pricing page — [Agentforce pricing](https://www.salesforce.com/agentforce/pricing/) (fetched); [Salesforce press release, 2025-10-14](https://www.salesforce.com/news/press-releases/2025/10/14/agentic-enterprise-announcement/) (search)

**HubSpot Breeze**
- The Breeze agents page names four items:
  - Customer agent: answers customer questions and resolves tickets.
  - Prospecting agent: researches accounts, finds contacts and drafts outreach.
  - Data agent: pulls insights from the CRM, calls and documents.
  - Breeze Assistant: answers grounded in the user's CRM data and role.
  - The page also says Agent Hub and the agent builder (formerly "Breeze studio") are available in the Starter, Professional and Enterprise editions.
  — [HubSpot Breeze AI agents](https://www.hubspot.com/products/artificial-intelligence/breeze-ai-agents) (fetched)
- The credits page lists more billable agents: Content agent, Nurture agent, Revenue agent (per invoice) and Knowledge base agent (per article) — [HubSpot Credits](https://www.hubspot.com/products/artificial-intelligence/credits) (fetched)
- Customer Agent and Prospecting Agent are available to Pro and Enterprise customers with a free 28-day trial. HubSpot claims the Customer Agent resolves 65% of conversations across more than 8,000 activated customers (vendor claim) — [HubSpot news, updated 2026-04-13](https://www.hubspot.com/company-news/hubspots-customer-agent-and-prospecting-agent-now-you-pay-when-the-task-is-complete) (fetched)

**Microsoft**
- Researcher and Analyst are first-party Microsoft 365 Copilot agents. Admins can block them, but users can't turn Researcher off themselves — [MS Learn: Researcher FAQ](https://learn.microsoft.com/en-us/microsoft-365/copilot/faq-researcher) (search)
- Copilot Studio builds agents and "agent flows". Agent flows are automations built in Copilot Studio that run standalone or with Copilot Studio agents — [MS Learn: Multistage and AI approvals, updated 2026-10-15](https://learn.microsoft.com/en-us/microsoft-copilot-studio/flows-advanced-approvals) (fetched)
- Agent 365 is "Microsoft's unified platform for managing AI agents built across Microsoft Copilot, Copilot Studio, Foundry, SharePoint, and third-party runtimes" — [MS Learn: Agent 365 data residency, updated 2026-10-21](https://learn.microsoft.com/en-us/microsoft-agent-365/admin/data-residency-protection-compliance) (fetched)

### Inferences
- Salesforce's and HubSpot's agents are organized around CRM business functions (service, sales, marketing, billing). Microsoft's first-party agents are organized around productivity and research, with business-process agents built in Copilot Studio.

### Gaps
- I could not fetch an authoritative, complete list of Salesforce standard agent templates from help.salesforce.com. The salesforce.com/agentforce/agents/ page returned 404. The list above comes from Trailhead summaries.
- I did not verify a full catalogue of Microsoft prebuilt agents, such as role agents for Sales, Service or Finance.

## Q2. How agents take actions, and which models are used or selectable

### Takeaway
All three vendors connect agents to actions inside their own platforms (Salesforce actions and flows, HubSpot CRM actions and the agent builder, Power Platform connectors and agent flows). Salesforce and Microsoft both offer a choice of models, including OpenAI and Anthropic, plus Gemini on Salesforce. HubSpot uses third-party LLM providers but publishes no official model picker in the sources I found.

### Cited Findings
- **Salesforce: actions and consumption.** The pricing page bills agent "actions" in Flex Credits: 20 credits per standard action and 30 per Agentforce Voice action. Example actions include "Answer Question with Knowledge" and "Customer Record Update" — [Agentforce pricing](https://www.salesforce.com/agentforce/pricing/) (fetched)
- **Salesforce: models.** Agentforce 360 adds model choice for the Atlas Reasoning Engine: Google Gemini joins OpenAI (including GPT-5) and Anthropic Claude. Claude is positioned for regulated industries (**Oct 2025, older than 12 months**) — [Salesforce press release, 2025-10-14](https://www.salesforce.com/news/press-releases/2025/10/14/agentic-enterprise-announcement/) (search); [Salesforce Developers blog, Oct 2025](https://developer.salesforce.com/blogs/2025/10/build-and-optimize-agents-with-new-agentforce-360-features) (search)
- **HubSpot: actions.** Custom agents built in the agent builder use credits, and each run is measured in "action units". The builder lets admins "control which actions run on their own" and test agents before going live. Workflows don't use credits — [HubSpot Breeze AI agents](https://www.hubspot.com/products/artificial-intelligence/breeze-ai-agents) (fetched)
- **HubSpot: models.** HubSpot uses AI service providers, including OpenAI. A third-party page (not HubSpot) lists OpenAI GPT-4.1, GPT-4.1 mini, GPT-5 Mini and nano plus Anthropic Claude models. Treat that list as unverified — [HubSpot KB: AI cloud infrastructure FAQ](https://knowledge.hubspot.com/account-security/hubspot-ai-cloud-infrastructure-frequently-asked-questions) (search); [webs.nl third-party blog](https://www.webs.nl/en/blog/hubspot-ai-and-customer-data-questions-you-should-answer-in-advance) (search, low confidence)
- **Microsoft: actions.** Agent flows use Power Platform connectors and actions, for example the "Human review" connector with "Run a multistage approval". Approval requests are answered in the Teams Approvals app, Outlook or the Power Automate portal — [MS Learn: Multistage and AI approvals](https://learn.microsoft.com/en-us/microsoft-copilot-studio/flows-advanced-approvals) (fetched)
- **Microsoft: model picker.** Makers choose the orchestration model from a dropdown. Each model carries a release tag (experimental, preview or generally available). OpenAI remains the default for new agents, and Anthropic Claude models were added alongside — [MS Learn: Select agent model](https://learn.microsoft.com/en-us/microsoft-copilot-studio/authoring-select-agent-model) (search); [MS blog: Anthropic joins the multi-model lineup in Copilot Studio](https://www.microsoft.com/microsoft-copilot/blog/copilot-studio/anthropic-joins-the-multi-model-lineup-in-microsoft-copilot-studio) (search)
- **Microsoft: AI approval stages.** The approvals doc's examples name GPT-o3 and GPT-4.1 and advise "favor GPT-o3 over GPT-4.1" — [MS Learn: Multistage and AI approvals](https://learn.microsoft.com/en-us/microsoft-copilot-studio/flows-advanced-approvals) (fetched)
- **Microsoft: other model claims (unverified).** Search results said Claude Opus 4.5, Sonnet/Opus 4.6, Sonnet 5, GPT-5.4, Claude Opus 5.5 and "GPT-6 Sol" are available or rolling out in Copilot Studio (a Microsoft blog dated Sep 2026 was cited). I did not fetch these pages. The Learn locales conflicted on where Sonnet 5 is available — [MS blog: Claude Opus 4.5 in Copilot Studio](https://www.microsoft.com/en-us/microsoft-copilot/blog/copilot-studio/announcing-claude-opus-4-5-in-copilot-studio/) (search); [Tech Community: More models, one Copilot](https://techcommunity.microsoft.com/blog/microsoft-copilot-blog/more-models-one-copilot/4559035) (search)

### Inferences
- Exact model lists change monthly at Salesforce and Microsoft. A comparison table should say "multi-model (OpenAI, Anthropic; plus Gemini on Salesforce)" rather than list version numbers.

### Gaps
- The model lists for Microsoft and HubSpot are not verified from fetched primary pages.
- I did not determine whether Salesforce supports bring-your-own-LLM in the current release.

## Q3. Human-in-the-loop features: approvals, guardrails, trust layers, audit trails

### Takeaway
- **Microsoft** has the most explicit approval primitive: multistage human and AI approvals in Copilot Studio agent flows, which are in preview. Approvers see a title and configured "details" or inputs, and choose approve or reject.
- **Salesforce** relies on the Agentforce (formerly Einstein) Trust Layer: zero data retention with LLM partners, masking, toxicity scoring and an audit trail. It also offers escalation to humans.
- **HubSpot** describes guardrails and per-action autonomy controls.
- None of the sources describe binding an approval cryptographically to a hash of the exact action payload. All of the approvals described are workflow approve/reject steps over configured fields.

### Cited Findings
**Microsoft**
- Multistage approvals have three stage types:
  - Manual stages: type "First to respond" or "Everyone must approve", with fields Title, Assigned to and Details.
  - AI stages: return Approve or Reject with a rationale.
  - Conditions between stages.
  - All three are in preview, and the doc is "prerelease documentation and is subject to change".
  — [MS Learn: Multistage and AI approvals, updated 2026-10-15](https://learn.microsoft.com/en-us/microsoft-copilot-studio/flows-advanced-approvals) (fetched)
- To use flow data in a manual stage, makers create String, Number or Boolean inputs and map flow variables to them. The approver sees these mapped values. The doc describes no integrity binding between what the approver saw and what the flow later executes — same source (fetched)
- Audit: AI-stage decisions and rationale are viewable in the Power Automate Approvals center History tab and on the "prompt builder activity" screen (input and output in JSON) — same source (fetched)
- Known limitations: you can't assign the same approver to multiple stages; file attachments aren't supported; ALM isn't supported. Microsoft advises keeping human stages for financial transactions, legal decisions and other sensitive approvals — same source (fetched)
- A separate "Request for information" action under Human review pauses an agent flow for human input — [MS Learn: Request information from human review](https://learn.microsoft.com/en-us/microsoft-copilot-studio/flows-request-for-information) (search)
- Agent 365 observability:
  - It captures agent runs, tool use, model or inference calls, timing, status and errors, and can include inputs and outputs.
  - It feeds the Microsoft 365 admin center, Purview and Defender.
  - Data is retained for 30 days.
  - Copilot Studio and Foundry agents send this data by default.
  — [MS Learn: Agent 365 data residency, updated 2026-10-21](https://learn.microsoft.com/en-us/microsoft-agent-365/admin/data-residency-protection-compliance) (fetched)

**Salesforce**
- The Trust Layer was renamed Agentforce Trust Layer (formerly Einstein Trust Layer). Its components include:
  - Zero data retention agreements with third-party LLM partners.
  - An audit trail that tracks a prompt through each step.
  - Logs that capture the masked data, the toxicity score of the response and the exact grounding data used.
  — [Salesforce Developers: Trust Layer](https://developer.salesforce.com/docs/ai/agentforce/guide/trust.html) (search; direct fetch returned 403); [Trailhead: Meet the Einstein Trust Layer](https://trailhead.salesforce.com/content/learn/modules/the-einstein-trust-layer/meet-the-einstein-trust-layer) (search)
- A Trailhead unit states that data masking for LLMs "is currently disabled for agents" but remains available for embedded features. The date is unknown, so verify — [Trailhead: Secure agents with the Einstein Trust Layer](https://trailhead.salesforce.com/content/learn/modules/conversational-marketing-fundamentals-for-marketing-cloud-next/secure-agents-with-the-einstein-trust-layer) (search)
- A Salesforce marketing page says the agent audit trail is stored in Data Cloud — [Salesforce: AI Stewardship Imperative (FS)](https://www.salesforce.com/financial-services/ai-stewardship-imperative-financial-services/) (search, marketing)
- Service Agent includes a support path for escalation to humans — [Trailhead: Get to know Agentforce functionality](https://trailhead.salesforce.com/content/learn/modules/introduction-to-agentforce/get-to-know-agentforce-functionality) (search)

**HubSpot**
- In the agent builder, you test agents before going live and "control which actions run on their own". Agents work "within the guardrails you set". The page describes no formal approval step for the four named agents — [HubSpot Breeze AI agents](https://www.hubspot.com/products/artificial-intelligence/breeze-ai-agents) (fetched)
- HubSpot does not permit its AI service providers to train on customer data and has "zero-day data retention where possible" commitments — [HubSpot KB: AI cloud infrastructure FAQ](https://knowledge.hubspot.com/account-security/hubspot-ai-cloud-infrastructure-frequently-asked-questions) (search)

### Inferences
- I found no vendor documentation for approval tied to an immutable payload digest. Microsoft's approvals present mapped input fields, and nothing documents verifying the executed action against the approved content. For the comparison table, mark this "not documented" rather than "absent".

### Gaps
- I could not fetch the Salesforce Help article on the Trust Layer (developer docs returned 403) or a current Agentforce approval or "human confirmation" feature page.
- I could not fetch HubSpot audit-log details for agent actions. The HubSpot AI Trust page URL tried (legal.hubspot.com/hubspot-ai-trust) returned 404.

## Q4. Deployment model, data residency and tenant isolation

### Takeaway
All three are SaaS only in the sources reviewed.
- **Microsoft** documents tenant-geography storage, EU Data Boundary commitments and logical tenant isolation for Agent 365. Agent 365 does not support Advanced Data Residency.
- **HubSpot** lists AI sub-processor locations per data center (US, EU, Canada, Australia).
- **Salesforce:** I did not verify residency for Agentforce.

### Cited Findings
- **Microsoft (Agent 365):**
  - It stores customer content in the tenant's default geography.
  - Some service-generated data may be replicated to the EU (for EU tenants) or the US (for all others).
  - It honors EU Data Boundary commitments.
  - It doesn't currently support Advanced Data Residency.
  - It "logically isolates all data accessed or processed by tenant" with Microsoft Entra authentication and authorization.
  - It is not yet a Core Online Service under the Product Terms.
  — [MS Learn: Agent 365 data residency, updated 2026-10-21](https://learn.microsoft.com/en-us/microsoft-agent-365/admin/data-residency-protection-compliance) (fetched)
- **Microsoft (Researcher):** Researcher adheres to the EU and Microsoft 365 boundaries and isn't trained on tenant data — [MS Learn: Researcher FAQ](https://learn.microsoft.com/en-us/microsoft-365/copilot/faq-researcher) (search)
- **Microsoft (in-country processing):** Microsoft announced in-country data processing for Microsoft 365 Copilot in 15 countries (**2025-11-04, older than 12 months**) — [Microsoft 365 blog, 2025-11-04](https://www.microsoft.com/en-us/microsoft-365/blog/2025/11/04/microsoft-offers-in-country-data-processing-to-15-countries-to-strengthen-sovereign-controls-for-microsoft-365-copilot/) (search)
- **HubSpot:** The sub-processors page lists AI-provider processing locations per customer data center (US, EU, Canada, Australia). For EEA-specific processing it refers to each provider's documentation — [HubSpot KB: AI cloud infrastructure FAQ](https://knowledge.hubspot.com/account-security/hubspot-ai-cloud-infrastructure-frequently-asked-questions) (search)

### Gaps
- **Salesforce:** I found no fetched source on Agentforce data residency or Hyperforce region support, nor on tenant isolation for agent runs or LLM calls. Mark as "not verified".
- **HubSpot:** I found no confirmed statement that Breeze LLM calls stay entirely in the EU.
- No on-premises or self-hosted option was found for any of the three. This is an absence of evidence, not a documented "no".

## Q5. Current public pricing (USD list)

### Takeaway
- **Salesforce:** Flex Credits ($500 per 100k credits; 20 credits = $0.10 per standard action), $2 per conversation, or per-user add-ons ($150 to $550 per user per month).
- **HubSpot:** HubSpot Credits at $0.01 each, with per-outcome rates (e.g. $0.50 per Customer Agent resolution).
- **Microsoft:** Copilot Studio credit packs ($200 per 25,000 credits per month) or pay-as-you-go; Microsoft 365 Copilot shown at $30.00.
- None of the three pricing pages shows an effective date.

### Cited Findings
**Salesforce** (no effective date shown; "provided for information purposes only and is subject to change") — [Agentforce pricing](https://www.salesforce.com/agentforce/pricing/) (fetched 2026-12-08)

| Item | USD list price | Notes |
|---|---|---|
| Salesforce Foundations | $0 | |
| Flex Credits | $500 per 100,000 credits | Standard action = 20 credits ($0.10); Agentforce Voice action = 30 credits ($0.15) |
| Conversations | $2 per conversation | Customer-facing agents |
| Agentforce add-ons (Sales, Service, Field Service, Operations) | $150 per user per month | |
| Agentforce Industries add-ons | $175 per user per month | |
| Max Edition | from $550 per user per month | Includes 2.75M Flex Credits per org per year |
| Agentforce User License | $5 per user per month | Requires Flex Credits |
| Agentforce Coworker User License | $50 per user per month | |
| Flat Fee Access | $125 per user per month | Comparison table only |
| Help Agent Resolutions | $2 | Comparison table only; no unit stated |

- Flex Credits and Conversations can't be used in the same org, and unused Flex Credits don't roll over.

**HubSpot** (no effective date on the credits page; © 2026) — [HubSpot Credits](https://www.hubspot.com/products/artificial-intelligence/credits) (fetched 2026-12-08)
- $0.010 per credit. Capacity pack: 1,000 credits for $10. Overage is pay-as-you-go at the current rate. Monthly credits expire at month end.

| Agent | Credits | USD equivalent |
|---|---|---|
| Content agent | 1,000 per piece | $10.00 |
| Prospecting agent | 100 per lead | $1.00 |
| Customer agent (messaging) | 50 per resolution | $0.50 |
| Customer agent (voice) | 50 per minute | $0.50 |
| Data agent | 10 per response | $0.10 |
| Nurture agent | 10 per email | $0.10 |
| Revenue agent | 500 per invoice | $5.00 |
| Knowledge base agent | 200 per article | $2.00 |

- The outcome-based pricing for Customer Agent ($0.50 per resolved conversation, previously $1.00 per conversation) and Prospecting Agent ($1.00 per recommended lead, previously a monthly fee per enrolled contact) took effect 2026-04-14 — [HubSpot news, updated 2026-04-13](https://www.hubspot.com/company-news/hubspots-customer-agent-and-prospecting-agent-now-you-pay-when-the-task-is-complete) (fetched)
- Included monthly credits by edition, from a help article (search; not fetched; may be outdated):
  - Starter 500, Pro 3,000, Enterprise 5,000 for most hubs.
  - Data Hub and Customer Platform: Pro 5,000, Enterprise 10,000.
  — [HubSpot KB: Understand HubSpot credits and billing](https://knowledge.hubspot.com/account-management/understand-hubspot-credits-and-billing) (search)

**Microsoft** (no dates on the page) — [Copilot Studio pricing](https://www.microsoft.com/en-us/microsoft-365-copilot/pricing/copilot-studio) (fetched 2026-12-08)
- Copilot Studio credit capacity pack: 25,000 Copilot Credits for $200.00 per pack per month. (My arithmetic: about $0.008 per credit. The page doesn't state this.)
- Pre-purchase plan (Copilot Credit Commit Units): "Save up to 20%".
- Pay-as-you-go: billed monthly in arrears through a linked Azure subscription.
- AI Flex Plan: "Coming Soon", no price.
- Microsoft 365 Copilot: shown at $30.00. The fetched text did not state the billing unit or term.
- The page gives no per-message or per-action credit rates.

### Gaps
- I did not retrieve Microsoft's per-feature Copilot Credit consumption rates (credits per generative answer or per action) or Agent 365 pricing. These are in the Copilot Studio licensing guide or billing documentation, which I did not fetch.
- The billing unit for the $30.00 Microsoft 365 Copilot price wasn't stated in the fetched text.
- The unit for Salesforce "Help Agent Resolutions" ($2) is not stated, and Salesforce pre-commit discount tiers are not public ("contact sales").
- HubSpot doesn't list the credit cost of Breeze Assistant or agent-builder action units on the credits page.
