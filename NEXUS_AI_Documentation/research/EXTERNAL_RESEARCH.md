# Cited evidence the NEXUS AI book needs

None of the eight competing products documents what sets NEXUS AI apart: an approval bound to the exact action payload, so that any change after approval invalidates it. Approval and pause features themselves are now standard. The four enterprise and automation suites (Salesforce Agentforce, HubSpot Breeze, Microsoft Copilot Studio, Zapier/Make) are SaaS-only in every source reviewed. The open frameworks that can be self-hosted, n8n, CrewAI and LangGraph, leave tenant isolation to whoever embeds them. n8n's licence also limits use to "internal business purposes". Model costs are small next to these platform fees. At list prices, one measured NEXUS AI run of **18,111 input and 4,716 output tokens costs about $0.004 on Claude Haiku 5.5, $0.167 on Claude Opus 5.5 and $0.063 on Gemini 4 Hydrogen**, and $0 on the Gemini free tier, where Google may use the content to improve its products. The design of NEXUS AI has strong prior art. The academic agent literature (ReAct, Reflexion, AutoGen and others) and oversight guidance (OpenAI's 2023 governance paper, the MCP specification) recommend human approval but stop short of payload binding. PSD2 "dynamic linking", "what you see is what you sign" and GitHub's stale-approval dismissal provide the binding pattern that NEXUS AI applies to agent tool calls. On governance, OWASP's 2025 LLM Top 10 and its December 2025 Top 10 for Agentic Applications, NIST AI 600-1, and EU AI Act Articles 14 and 50 give the book standards to map its six controls onto. The Digital Omnibus moved the Annex III high-risk deadline to 2 December 2027. Finally, the market data shows why small businesses are the target: official statistics put AI use at about **20% of firms**, and **small EU firms use AI at under a third the rate of large ones (17% vs 55%)**. Meanwhile **41% of US small businesses run six or more technology platforms**. Several figures could be confirmed only through search summaries, not the publisher's own page. They are flagged throughout and listed together in the last section before the references.

All URLs were accessed 2026-12-08. Bracketed numbers refer to the numbered reference list at the end.

## Eight competitors offer approval steps, but none ties approval to the payload

### What each product is and where it runs

The eight products fall into three groups. Salesforce, HubSpot and Microsoft sell agents inside their own SaaS platforms. Zapier and Make sell hosted workflow automation with an agent step added. n8n, CrewAI and LangGraph are code or source you can run yourself. Salesforce now brands its offering **Agentforce 360**, generally available since 14 October 2025 ([Salesforce press release](https://www.salesforce.com/news/press-releases/2025/10/14/agentic-enterprise-announcement/) [2], search-only). Trailhead describes its standard agents as Service Agent, Sales Development Rep, Employee Agent, Sales Coach and Agentforce for Setup, with availability depending on the org's licences ([Trailhead](https://trailhead.salesforce.com/content/learn/modules/introduction-to-agentforce/get-to-know-agentforce-functionality) [4], search-only). HubSpot's Breeze lineup names a Customer, Prospecting and Data agent plus Breeze Assistant. The agent builder (formerly "Breeze studio") is available in Starter, Professional and Enterprise ([HubSpot Breeze](https://www.hubspot.com/products/artificial-intelligence/breeze-ai-agents) [9]). The credits page adds Content, Nurture, Revenue and Knowledge-base agents ([HubSpot Credits](https://www.hubspot.com/products/artificial-intelligence/credits) [10]). Microsoft has three parts:

| Microsoft product | What it is |
|---|---|
| Microsoft 365 Copilot | Ships first-party agents (Researcher, Analyst) ([MS Learn](https://learn.microsoft.com/en-us/microsoft-365/copilot/faq-researcher) [17], search-only) |
| Copilot Studio | Builds custom agents and "agent flows" ([MS Learn](https://learn.microsoft.com/en-us/microsoft-copilot-studio/flows-advanced-approvals) [14]) |
| Agent 365 | "Microsoft's unified platform for managing AI agents" across Copilot, Copilot Studio, Foundry, SharePoint and third-party runtimes ([MS Learn](https://learn.microsoft.com/en-us/microsoft-agent-365/admin/data-residency-protection-compliance) [16]) |

Zapier no longer sells agents as a separate product. **Zapier Agents is now "AI by Zapier"**, and every agent capability "now lives inside a single AI step in the Zap editor" ([Zapier blog](https://zapier.com/blog/zapier-agents-is-now-ai-by-zapier/) [23]; the post is undated). Make builds its AI Agents in its visual scenario builder, with a "Reasoning panel" that shows each decision ([Make AI Agents](https://www.make.com/en/ai-agents) [26]). n8n is "fair-code": most of its code is under the Sustainable Use License, which allows use "only for your own internal business purposes". `.ee` files require an Enterprise licence ([n8n LICENSE.md](https://raw.githubusercontent.com/n8n-io/n8n/master/LICENSE.md) [31]). CrewAI (about 61.6k GitHub stars) and LangGraph (about 46.0k) are **MIT-licensed Python frameworks** ([CrewAI GitHub](https://github.com/crewAIInc/crewAI) [34]; [LangGraph GitHub](https://github.com/langchain-ai/langgraph) [39]). Each has a commercial platform: CrewAI AMP, and LangSmith, whose "Agent Server" is the former LangGraph Platform/Deployment ([LangChain pricing](https://www.langchain.com/pricing) [42]).

Deployment splits along the same lines. No source showed a self-hosted option for Salesforce, HubSpot, Microsoft, Zapier or Make. That is an absence of evidence, not a documented "no". Microsoft gives the most detail on data handling. Agent 365 stores content in the tenant's default geography, honours EU Data Boundary commitments, does **not** support Advanced Data Residency, and "logically isolates all data accessed or processed by tenant" ([MS Learn](https://learn.microsoft.com/en-us/microsoft-agent-365/admin/data-residency-protection-compliance) [16]). HubSpot lists AI sub-processor locations for its US, EU, Canada and Australia data centres ([HubSpot KB](https://knowledge.hubspot.com/account-security/hubspot-ai-cloud-infrastructure-frequently-asked-questions) [12], search-only). Salesforce residency for Agentforce was not verified.

The self-hostable options differ by product:

| Product | Self-hosting and separation options |
|---|---|
| n8n | Free Community Edition; Business plan is self-hosted only; separation is by "projects" (1 on Starter up to unlimited on Enterprise) ([n8n pricing](https://n8n.io/pricing/) [32]) |
| CrewAI AMP | Deploys "on CrewAI cloud, your own VPC, or your own infrastructure" ([CrewAI pricing](https://www.crewai.com/pricing) [38]) |
| LangSmith | Cloud in the US or EU; Hybrid and Self-Hosted are Enterprise-only ([LangChain pricing](https://www.langchain.com/pricing) [42]) |

No vendor page documents tenant-level isolation for the end customers of a product built on top of it. Two inferences follow for a multi-tenant product like NEXUS AI. First, embedding an MIT library means implementing tenancy yourself, for example with PostgreSQL RLS. Second, n8n's "internal business purposes" clause appears to rule out offering n8n itself to third parties without a commercial licence. That second reading comes from the licence text; no n8n page confirms it.

| Product | Type and licence | Agent capability | Self-hosting / tenancy |
|---|---|---|---|
| Salesforce Agentforce | Proprietary SaaS (CRM) | Standard agent templates; actions billed per use; models from OpenAI, Anthropic and Gemini (search-only [2][3]) | SaaS only; residency not verified |
| HubSpot Breeze | Proprietary SaaS (CRM) | Named agents plus agent builder; "control which actions run on their own" [9]; model list unverified | SaaS only; AI sub-processors by region [12] |
| Microsoft Copilot Studio / M365 Copilot | Proprietary SaaS | Agents and agent flows over Power Platform connectors; model picker, OpenAI default, Anthropic added (search-only [18][19]) | SaaS; tenant geography, EU Data Boundary, logical tenant isolation [16] |
| Zapier | Proprietary SaaS | AI step with tool picker; model tiers or named model [23] | Cloud only [22] |
| Make | Proprietary SaaS | AI Agents in scenario builder; reasoning panel [26] | Cloud only [25] |
| n8n | Fair-code (Sustainable Use License + `.ee` Enterprise) | AI Agent node with tool sub-nodes [33] | Self-hostable; projects; licence limited to internal use [31][32] |
| CrewAI | MIT framework + AMP | Crews (multi-agent) and Flows; unified `Memory` class [35] | Library anywhere; AMP cloud/VPC/on-prem [38] |
| LangGraph / LangChain | MIT framework + LangSmith | Durable execution, checkpointed state, short- and long-term memory [39][40] | Library anywhere; LangSmith Cloud US/EU, Hybrid and Self-Hosted Enterprise-only [42] |

### Approval features are everywhere, payload binding is nowhere

Every product has some way to pause for a human. In every one, the approval attaches to a paused run, thread or form, not to a digest of the action content.

| Product | How a human approves | What is or isn't bound |
|---|---|---|
| Microsoft Copilot Studio | Multistage approvals, still **in preview**: manual stages ("First to respond" or "Everyone must approve"), AI stages that return Approve/Reject with a rationale, and conditions between stages. Approvers see mapped String/Number/Boolean inputs [14] | The doc describes nothing that ties what the approver saw to what the flow executes. AI-stage decisions are logged in the Approvals center history |
| Zapier | A "Request approval" step lets reviewers "edit the Zap's output" before approving; decisions go to the audit log [24]. The AI step's "Require approval before running" is **off by default**, and the step pauses for a human if a run exceeds 75 tasks [23] | Reviewer can change the output, so approved and proposed content can differ |
| n8n | When the AI Agent calls a tool with review enabled, the reviewer sees "which tool the AI wants to use and with what parameters". On approval, the tool runs "with the AI-specified input" [33] | No binding mechanism documented |
| LangGraph | `interrupt()` pauses a checkpointed thread until `Command(resume=...)`; the node "restarts from the beginning" on resume, so side effects must be idempotent [40] | Approval tied to `thread_id`; resume can override arguments |
| LangChain `HumanInTheLoopMiddleware` | Approve, edit, reject or respond, keyed by `tool_call_id` [41] | Edit decision changes arguments after review |
| CrewAI AMP | Resume call carries `execution_id`, `task_id` and `is_approve` [37] | Tied to the execution, not the content |
| Make | FAQ says only "add manual approvals" [26] | Mechanics not documented |
| Salesforce | Agentforce Trust Layer: zero data retention with LLM partners, an audit trail, and logs of masked data and toxicity scores ([Salesforce Developers](https://developer.salesforce.com/docs/ai/agentforce/guide/trust.html) [6], search-only; page returned 403) | Not an approval primitive |
| HubSpot | Agents work "within the guardrails you set" [9] | No formal approval step documented for the named agents |

Two documentation gaps matter here. A Trailhead unit says LLM data masking "is currently disabled for agents" ([Trailhead](https://trailhead.salesforce.com/content/learn/modules/conversational-marketing-fundamentals-for-marketing-cloud-next/secure-agents-with-the-einstein-trust-layer) [8], search-only, undated). It needs checking before print. Microsoft's own guidance is to keep human stages for financial, legal and other sensitive approvals [14].

The book's comparison table should mark payload binding as **"not documented"** for all eight rather than "absent". The evidence is consistent but comes from documentation reviewed, not an exhaustive audit. The two editing designs (Zapier "edit output", LangChain "edit") are the strongest counter-argument to strict hash binding. A human who legitimately amends the payload is approving a different payload. A payload-bound design handles this by re-hashing the edited payload as the new approved content.

### Public prices use eight different billing units

The products are hard to compare because each bills in a different unit: actions, conversations, credits, tasks, executions, or seats plus compute units. None of the official pricing pages shows an effective date.

| Product | Public list price (USD unless noted) | Billing unit | Verification |
|---|---|---|---|
| Salesforce Agentforce | Foundations $0; Flex Credits **$500 per 100,000** (standard action 20 credits = $0.10; Voice action 30 = $0.15); **$2 per conversation**; add-ons $150/user/mo (Industries $175); Max Edition from $550/user/mo; Agentforce User License $5/user/mo [1] | Credits, conversations, or seats | Fetched. Flex Credits and Conversations can't be combined in one org; the unit for "Help Agent Resolutions $2" isn't stated |
| HubSpot Breeze | **$0.01 per credit**; Customer agent 50 credits ($0.50) per resolution; Prospecting 100 ($1.00) per lead; Content 1,000 ($10) per piece; Data and Nurture 10 ($0.10); Revenue 500 ($5) per invoice; KB 200 ($2) per article [10] | Credits per outcome | Fetched. Outcome pricing in effect since 2026-04-14 [11]. Included credits per edition are search-only [13] |
| Microsoft Copilot Studio | **$200 per 25,000 Copilot Credits per month**; pre-purchase "save up to 20%"; pay-as-you-go via Azure; Microsoft 365 Copilot shown at **$30.00** [20] | Credits | Fetched. Billing unit for the $30.00 wasn't stated; per-feature credit rates not retrieved |
| Zapier | Free $0 (100 tasks/mo, two-step Zaps); Pro **$19.99/mo billed annually** ($29.99 monthly) for 750 tasks; Team from $69/mo annually for 2,000 tasks; Enterprise custom [22] | Tasks (AI steps bill as tasks at 1x, 3x or 5x by model tier [23]) | Fetched. Per-model AI rates page not fetched |
| Make | Free 1,000 credits/mo; Core, Pro, Teams, Enterprise [25] | Credits | **Official USD prices not readable.** Third-party figures conflict: $12/$21/$38 [27][28], $16/$28/$51 [29], $9/$16/$29 [30] |
| n8n | Starter **€20/mo**, Pro €50/mo (Cloud, billed annually); Business €667/mo (self-hosted); Community free; Enterprise contact sales [32] | Executions | Page showed EUR only; **no USD verified** |
| CrewAI | Basic free (50 workflow executions/mo); Enterprise "Custom" [38] | Executions | No USD amounts published |
| LangSmith (LangGraph) | Developer $0 (1 seat, 5k traces/mo); Plus **$39/seat/mo** (10k traces); Enterprise custom; 1 LSU = $1.00; Agent Server runtime 0.0675 LSU per vCPU-hour [42] | Seats, traces and LSUs | Fetched. Per-trace overage not shown |

Two pricing facts are useful for the book's argument. HubSpot moved to paying per outcome. Zapier now charges for AI steps in its ordinary task currency. Both are converging on the "pay per completed action" model that an approval gateway naturally meters.

## One measured run costs between $0.004 and $0.33 at list prices

### Anthropic publishes four current models at a 400-fold price spread

Anthropic's docs list the four IDs that the NEXUS AI catalog uses, `claude-fable-5-2`, `claude-opus-5-5`, `claude-sonnet-5-5` and `claude-haiku-5-5`, as the "Latest models". All four have a 1M-token context window and 128K max output, and Anthropic recommends Opus 5.5 "for most workloads" ([Anthropic Models overview](https://platform.claude.com/docs/en/about-claude/models/overview) [44]). The pricing page was transcribed verbatim ([Anthropic Pricing](https://platform.claude.com/docs/en/about-claude/pricing) [43]).

| Model (API ID) | Input $/MTok | Output $/MTok | Cache hit | Batch (in/out) |
|---|---|---|---|---|
| Claude Fable 5.2 (`claude-fable-5-2`) | $8 | $40 | $0.20 | $4 / $20 |
| Claude Opus 5.5 (`claude-opus-5-5`) | $4 | $20 | $0.20 | $2 / $10 |
| Claude Sonnet 5.5 (`claude-sonnet-5-5`) | $2 | $10 | $0.10 | $1 / $5 |
| Claude Haiku 5.5 (`claude-haiku-5-5`), prompt up to 100k tokens | $0.10 | $0.50 | $0.01 | $0.05 / $0.25 |
| Claude Haiku 5.5, prompt over 100k tokens | $0.50 | $2.50 | $0.05 | $0.25 / $1.25 |

Five modifiers on that page matter for the book [43]:

| Modifier | What the page says |
|---|---|
| Web search | **$10 per 1,000 searches** plus token costs; failed searches aren't billed |
| Web fetch | No charge beyond tokens |
| US data residency | `inference_geo: "us"` multiplies all token categories by **1.1** |
| Tokenizer | Claude 4.7 and later use a tokenizer that "produces approximately 30% more tokens for the same text" |
| Free tier | "The Claude API has no free tier or self-serve trial"; minimum credit purchase is $5 |

### Gemini is cheaper per token, its free tier carries a data-use cost, and 3.6 Flash doubles in January

Google's pricing page is now served from aistudio.google.com. It could only be read through a summarising fetch tool, so the figures below are that tool's restatement, cross-checked in a second targeted fetch, not verbatim cell text ([Gemini Pricing](https://aistudio.google.com/docs/pricing) [45]). Google lists `gemini-4-hydrogen` as recommended for new projects, and `gemini-3.6-flash` and `gemini-3.5-flash-lite` as Stable ([Gemini Models](https://aistudio.google.com/docs/models) [46]).

| Model (ID) | Standard input $/MTok | Standard output $/MTok (incl. thinking) | Batch/Flex | Free tier |
|---|---|---|---|---|
| Gemini 4 Hydrogen (`gemini-4-hydrogen`) | $1.50 | $7.50 | $0.75 / $3.75 | Free of charge |
| Gemini 3.6 Flash (`gemini-3.6-flash`), through 2026-12-31 | $0.75 | $3.75 | $0.375 / $1.875 | Free of charge |
| Gemini 3.6 Flash, from 2027-01-01 | **$1.50** | **$7.50** | — | Free of charge |
| Gemini 3.5 Flash-Lite (`gemini-3.5-flash-lite`) | $0.30 | $2.50 | $0.15 / $1.25 | Free of charge |

The free tier costs nothing in money but has a data-use cost. Google's table marks "Used to improve our products" **Yes for the free tier and No for paid** on every model [45]. The API terms (effective 2026-03-23) add that "human reviewers may read, annotate, and process your API input and output". They warn users not to submit "sensitive, confidential, or personal information" to the Unpaid Services. They also require API clients offered to users in the EEA, Switzerland or the UK to use Paid Services only ([Gemini API Terms](https://aistudio.google.com/docs/terms) [48]).

Grounding with Google Search is **not available on the free tier** (it "can be tested in Google AI Studio"). On the paid tier, Gemini 3 and newer models share **5,000 free search requests per month**, then pay **$14 per 1,000**, with a default cap of 1,500 requests a day per project [45]. Free-tier RPM/TPM/RPD limits for these three models are **not published** on the rate-limits page, which sends readers to AI Studio ([Gemini Rate limits](https://aistudio.google.com/docs/rate-limits) [47]). The book should do the same rather than print numbers.

### The worked cost of 18,111 input plus 4,716 output tokens

The formula is cost = input tokens/1,000,000 × input price + output tokens/1,000,000 × output price. The totals below assume standard pricing, no caching, no batch, no tool fees and global routing, using the prices in [43] and [45].

| Model | Input cost | Output cost | **Total per run (USD)** |
|---|---|---|---|
| claude-fable-5-2 | $0.144888 | $0.188640 | **$0.333528** |
| claude-opus-5-5 | $0.072444 | $0.094320 | **$0.166764** |
| claude-sonnet-5-5 | $0.036222 | $0.047160 | **$0.083382** |
| gemini-4-hydrogen | $0.0271665 | $0.035370 | **$0.0625365** |
| gemini-3.6-flash, from 2027-01-01 | $0.0271665 | $0.035370 | **$0.0625365** |
| gemini-3.6-flash, through 2026-12-31 | $0.01358325 | $0.017685 | **$0.03126825** |
| gemini-3.5-flash-lite | $0.0054333 | $0.011790 | **$0.0172233** |
| claude-haiku-5-5 (prompt under 100k) | $0.0018111 | $0.002358 | **$0.0041691** |
| Any Gemini model, free tier | — | — | **$0** (content may be used to improve Google products) |

Two variants are easy to derive. Batch halves every total; Opus 5.5 becomes $0.083382. US data residency multiplies Claude totals by 1.1; Opus 5.5 becomes $0.1834404. A run that adds one Claude web search adds $0.01, and one billed Gemini grounding request adds $0.014 beyond the free allowance.

Three caveats belong in the book next to these numbers. First, the token counts are tokenizer-specific: the same text would produce different counts on another provider, and Anthropic's newer tokenizer alone inflates counts by about 30%. The cross-provider table therefore holds token counts fixed for illustration. It is not a like-for-like cost. Second, Gemini output prices include thinking tokens, so a measured "output" figure must be checked to confirm it includes them. Third, the notes don't record which provider and model produced the 18,111/4,716 measurement. The book should state it.

## Payload-bound approval applies proven patterns from payments, signatures and code review to agents

### The agent literature supplies the vocabulary but not the binding

The agent chapter can rest on a set of verified arXiv papers.

| Theme | Papers |
|---|---|
| Reasoning and planning | Chain-of-Thought prompting ([Wei et al. 2022](https://arxiv.org/abs/2201.11903) [49]); Tree of Thoughts ([Yao et al. 2023](https://arxiv.org/abs/2305.10601) [51]) |
| The agent loop | ReAct, which interleaves thoughts, actions and observations and is the clearest academic line between an agent and a chatbot ([Yao et al. 2022](https://arxiv.org/abs/2210.03629) [50]) |
| Tool use | Toolformer ([Schick et al. 2023](https://arxiv.org/abs/2302.04761) [52]); HuggingGPT ([Shen et al. 2023](https://arxiv.org/abs/2303.17580) [53]) |
| Memory | Generative Agents, UIST '23, DOI verified via Crossref ([Park et al. 2023](https://arxiv.org/abs/2304.03442) [54]); MemGPT ([Packer et al. 2023](https://arxiv.org/abs/2310.08560) [55]) |
| Reflection and recovery | Reflexion ([Shinn et al. 2023](https://arxiv.org/abs/2303.11366) [56]); Voyager's skill library and self-verification ([Wang et al. 2023](https://arxiv.org/abs/2305.16291) [60]) |
| Multi-agent delegation | AutoGen ([Wu et al. 2023](https://arxiv.org/abs/2308.08155) [57]); MetaGPT ([Hong et al. 2023](https://arxiv.org/abs/2308.00352) [58]); CAMEL ([Li et al. 2023](https://arxiv.org/abs/2303.17760) [59]) |
| Surveys | Wang et al., *Frontiers of Computer Science* 2024 [61]; Xi et al., *Science China Information Sciences* 2025 [62]. Both DOIs verified via Crossref |

Anthropic's "Building effective agents" (19 December 2024) gives the industry definition the book needs. Workflows are LLMs and tools "orchestrated through predefined code paths". Agents are systems where "LLMs dynamically direct their own processes and tool usage" ([Anthropic](https://www.anthropic.com/research/building-effective-agents) [64]).

Several benchmarks support the case for deterministic safeguards. The most relevant is τ-bench, which scores policy-bound tool agents talking with a simulated user and reports reliability across repeated trials (pass^k) ([Yao et al. 2024](https://arxiv.org/abs/2406.12045) [68]). An agent that succeeds only some of the time needs a gate that never fails open. "AI Agents That Matter" adds that agent evaluations should report cost alongside accuracy ([Kapoor et al. 2024](https://arxiv.org/abs/2407.01502) [69]). That supports publishing the per-run costs above. AgentBench [65], WebArena [66] and SWE-bench [67] round out the evaluation landscape.

Human-oversight guidance converges on approval gates but stops at the user interface. OpenAI's "Practices for Governing Agentic AI Systems" includes §4.2, "Constraining the Action-Space and Requiring Approval", for actions such as "independently initiating an irreversible large financial transaction". It names the core difficulty: making sure the user "has enough context to sufficiently understand the implications of the action they're approving" when approvals are numerous ([Shavit et al., OpenAI](https://cdn.openai.com/papers/practices-for-governing-agentic-ai-systems.pdf) [70]). That is approval fatigue. The MCP specification (2025-06-18) says "there SHOULD always be a human in the loop with the ability to deny tool invocations". It says clients SHOULD "Show tool inputs to the user before calling the server" and "Log tool usage for audit purposes" ([MCP Tools](https://modelcontextprotocol.io/specification/2025-06-18/server/tools) [76]). It also concedes that MCP "cannot enforce these security principles at the protocol level" ([MCP spec](https://modelcontextprotocol.io/specification/2025-06-18) [75]).

Other research supports keeping humans involved. Feng et al. define five autonomy levels by the user's role ([arXiv:2506.12469](https://arxiv.org/abs/2506.12469) [71]); the level names need re-checking. Mitchell et al. argue "Fully Autonomous AI Agents Should Not be Developed" ([arXiv:2502.02649](https://arxiv.org/abs/2502.02649) [72]). Chan et al. (FAccT 2024) propose agent identifiers and activity logging ([arXiv:2401.13138](https://arxiv.org/abs/2401.13138) [73]). ToolEmu classifies risky tool calls before deployment ([arXiv:2309.15817](https://arxiv.org/abs/2309.15817) [74]). **No peer-reviewed paper found proposes hash-binding an agent approval to the exact tool-call arguments.** That is a "not found in the sources checked" result, not proof the idea is new.

### Four precedents bind an authorization to specific content

The binding pattern comes from outside AI.

**PSD2 dynamic linking.** Commission Delegated Regulation (EU) 2018/389, Article 5, requires the authentication code to be "specific to the amount of the payment transaction and the payee". It provides that "any change to the amount or the payee results in the invalidation of the authentication code" ([EUR-Lex](https://eur-lex.europa.eu/eli/reg_del/2018/389/oj) [82]; [EBA Q&A](https://eba.europa.eu/single-rule-book-qa/qna/view/publicId/2019_4556) [84]). **Verification is partial:** EUR-Lex blocked the fetcher, so the wording comes from search excerpts and EBA Q&As.

**WYSIWYS ("what you see is what you sign").** Conventionally traced to Landrock and Pedersen, *Information Security Technical Report* 3(2), 1998. It requires that the signed content equal what was displayed. The citation is confirmed **only through secondary sources** ([Wikipedia](https://en.wikipedia.org/wiki/WYSIWYS) [86]; [Cryptomathic](https://cryptomathic.com/blog/exploring-the-wysiwys-concept-what-you-see-is-what-you-sign) [87]).

**Two-person integrity.** NIST's glossary defines it as requiring "the presence of at least two authorized persons" ([NIST CSRC](https://csrc.nist.gov/glossary/term/two_person_integrity) [88]).

**GitHub branch protection.** GitHub can "Dismiss stale pull request approvals when new commits are pushed" that "affect the diff". It can also require the most recent push to be "approved by someone other than the person who pushed it" ([GitHub Docs](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches) [89]).

Taken together, PSD2 supplies binding plus invalidation on change, WYSIWYS supplies display equals execution, two-person integrity supplies separation of duties, and GitHub supplies the software analogue. The defensible novelty claim is therefore narrow. NEXUS AI **applies** these patterns to LLM tool calls, enforcing in the gateway what MCP only recommends in the UI.

The book's deterministic "figures check" is positioned the same way. The attribution literature checks claims probabilistically, using NLI models or retrieval rather than exact matching against a verified fact sheet: ALCE [77], Liu et al.'s audit of generative search engines [78], FActScore [79], RARR [80] and Self-RAG [81]. None of the sources checked describes a purely deterministic check of numbers against a fact sheet.

## OWASP, NIST and the EU AI Act give the six controls a standards map

### Agentic risk lists and prompt-injection research

The current OWASP LLM list is the **2025 edition**, LLM01 Prompt Injection through LLM10 Unbounded Consumption, including **LLM06 Excessive Agency** ([OWASP GenAI](https://genai.owasp.org/llm-top-10/) [90]). The same page links an "LLM Top 10 for 2026" without describing it, so treat 2025 as current until that is verified. OWASP released the **Top 10 for Agentic Applications for 2026 on 9 December 2025**, ASI01 Agent Goal Hijack through ASI10 Rogue Agents, with v1.1 of its Agentic AI Threats and Mitigations guide ([OWASP announcement](https://genai.owasp.org/2025/12/09/owasp-top-10-for-agentic-applications-the-benchmark-for-agentic-security-in-the-age-of-autonomous-ai/) [93]). The per-item mitigations are in a PDF that was not read. The "least agency" principle attributed to it is **unverified** at OWASP ([TechRepublic](https://www.techrepublic.com/article/news-owasp-ai-agent-risk-list/) [95]).

The author's mapping, not OWASP's, links each NEXUS AI control to these lists:

| NEXUS AI control | OWASP items |
|---|---|
| Prompt-injection boundary (C3) | LLM01 and ASI01 |
| Approval gateway (C2) | LLM06 and ASI02; its UI addresses ASI09 Human-Agent Trust Exploitation |
| Per-org RLS (C1) and encrypted OAuth tokens (C5) | ASI03 and LLM02 |
| Append-only audit log (C6) | ASI08 and ASI10 (detection and forensics) |

The prompt-injection literature explains why C3 alone is not enough. Perez and Ribeiro introduced goal hijacking and prompt leaking ([arXiv:2211.09527](https://arxiv.org/abs/2211.09527) [96]). Greshake et al. introduced **indirect** prompt injection through retrieved data ([arXiv:2302.12173](https://arxiv.org/abs/2302.12173) [97]). This is exactly the threat posed by inbound email, Slack and webhook content. Spotlighting, which marks input provenance, cut attack success from over 50% to under 2% on GPT-family models ([Hines et al.](https://arxiv.org/abs/2403.14720) [98]). That is a reduction, not a guarantee. CaMeL separates control flow from untrusted data and solved 77% of AgentDojo tasks with provable security, against 84% undefended ([Debenedetti et al.](https://arxiv.org/abs/2503.18813) [99]). It improves on Willison's Dual LLM pattern ([Willison](https://simonwillison.net/2023/Apr/25/dual-llm-pattern/) [100]). The research verdict is that design, not prompting, must constrain what untrusted data can trigger. That is the role C2 plays as a deterministic backstop.

### NIST and EU AI Act

NIST AI 600-1 (July 2024, DOI 10.6028/NIST.AI.600-1) profiles the AI RMF's GOVERN, MAP, MEASURE and MANAGE functions for generative AI and names 12 risks ([NIST AI 600-1](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) [103]). Three map directly to NEXUS AI controls:

| NIST AI 600-1 risk | NEXUS AI control |
|---|---|
| Human-AI Configuration (including automation bias) | Approval UX |
| Information Security | Injection boundary (C3) and SSRF guard (C4) |
| Value Chain and Component Integration | Third-party LLMs and OAuth integrations |

AI RMF 1.0 itself was not fetched [104]. The name of risk 1 (CBRN) and a reported 2025 revision effort are unverified.

EU AI Act **Article 14** requires high-risk systems to be "effectively overseen by natural persons" with measures "commensurate with the risks, level of autonomy and context of use". Overseers must be able to stay aware of "automation bias", to override or reverse output, and to interrupt via a "'stop' button or a similar procedure" ([AI Act Explorer, Art. 14](https://artificialintelligenceact.eu/article/14/) [105]). The approval gateway and audit log are natural evidence for these duties. **Article 50** requires disclosure that people are interacting with AI and machine-readable marking of synthetic output ([Art. 50](https://artificialintelligenceact.eu/article/50/) [106]). That matters for AI-drafted outbound email.

The **Digital Omnibus on AI** is reported as Regulation (EU) 2026/1744, in force 27 July 2026 ([AI Act Explorer, Digital Omnibus](https://artificialintelligenceact.eu/ai-act-explorer/digital-omnibus/) [107]; [Gibson Dunn](https://www.gibsondunn.com/eu-ai-act-omnibus-agreement-postponed-high-risk-deadlines-and-other-key-changes/) [109]). It changes these dates:

| Obligation | Original date | Date after the Omnibus |
|---|---|---|
| Annex III high-risk obligations | 2 August 2026 | **2 December 2027** |
| Annex I high-risk obligations | 2 August 2027 | **2 August 2028** |
| Art. 50(2) for systems already on the market | — | Grace period to **2 December 2026** |
| Prohibitions and Art. 50 generally | — | Original dates kept |

The Omnibus number and dates were **not verified on EUR-Lex**. Sources also disagree on whether 2 December 2027 is fixed or a fallback tied to the availability of standards. The original 2024/1689 timeline (in force 1 August 2024; prohibitions 2 February 2025; GPAI 2 August 2025; general application 2 August 2026) is well established but was not re-fetched ([EUR-Lex](https://eur-lex.europa.eu/eli/reg/2024/1689/oj) [111]). A general-purpose business OS is probably not high-risk unless a customer deploys it for Annex III uses such as employment or credit decisions. That is an inference, not a legal opinion.

### Engineering references for tenancy, webhooks, passwords and OAuth

**PostgreSQL RLS.** With RLS enabled and no policy, "a default-deny policy is used". Superusers and BYPASSRLS roles "always bypass" RLS, and table owners do too unless FORCE ROW LEVEL SECURITY is set ([PostgreSQL docs, current = v19](https://www.postgresql.org/docs/current/ddl-rowsecurity.html) [112]). AWS prescriptive guidance treats RLS as required for pooled multi-tenancy, using a `current_setting('app.current_tenant')` policy ([AWS](https://docs.aws.amazon.com/prescriptive-guidance/latest/saas-multitenant-managed-postgresql/rls.html) [114]). It also warns about connection management ([AWS blog](https://aws.amazon.com/blogs/database/enforce-row-level-security-with-the-rds-data-api) [117]). C1 should therefore use a non-owner NOBYPASSRLS role (or FORCE), set the org context with `SET LOCAL`, and apply both USING and WITH CHECK. The CREATE POLICY page itself was not fetched [113].

**SSRF.** OWASP's SSRF cheat sheet accepts blocklists for user-supplied webhook URLs but warns "Deny-lists are bypass-prone". It lists the ranges to block, including 169.254.169.254 and the metadata hosts. It says to canonicalise IPv4-mapped and NAT64 addresses, and notes that "Domain allowlisting alone does not prevent DNS rebinding", so resolved IPs must be pinned. It also says to disable redirects ([OWASP SSRF](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) [118]).

**Password storage.** OWASP specifies "Argon2id with a minimum configuration of 19 MiB of memory, an iteration count of 2, and 1 degree of parallelism". Its fallbacks are scrypt N=2^17, legacy bcrypt with work factor ≥10, and PBKDF2-HMAC-SHA256 at 600,000 iterations for FIPS ([OWASP Password Storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) [119]).

**OAuth.** **RFC 9700 (BCP 240, January 2025)** requires PKCE for public clients (S256). It says the implicit grant SHOULD NOT be used, ROPC MUST NOT be used, and redirect URIs need exact matching ([RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html) [120]). Only about 70% of it was read.

**TOTP and PKCE.** RFC 6238 (TOTP, 30-second step, no OTP reuse) [121] and RFC 7636 (PKCE) [122] were **not re-fetched**. Spot-check both.

**Audit logging.** No standard for the append-only audit log (C6) was researched. OWASP's Logging Cheat Sheet or NIST SP 800-92 are candidates.

## Small firms adopt AI at a third to half the large-firm rate while juggling six or more platforms

Official statistics are lower than vendor surveys and more credible. The US Census Bureau's BTOS put AI use at **19.8% of US businesses** for the period ending 3 May 2026. By size, 37% of firms with 250+ employees use AI, against **under 20% of firms with four or fewer employees** (no exact figure given). The question changed in November 2025 to "any business function", so earlier figures aren't comparable ([US Census Bureau](https://census.gov/library/stories/2026/05/ai-use-businesses.html) [123]). Eurostat reports **20.0% of EU enterprises** with 10+ employees used AI in 2025, up from 13.5% in 2024 ([Eurostat](https://ec.europa.eu/eurostat/web/products-eurostat-news/w/ddn-20251211-2) [127]). By size that is **17% of small (10–49), 30.36% of medium and 55.03% of large firms**; micro-enterprises are excluded ([Eurostat Statistics Explained](https://ec.europa.eu/eurostat/statistics-explained/index.php?title=Use_of_artificial_intelligence_in_enterprises) [128]). The OECD's late-2024 survey of 5,000+ SMEs in seven countries found generative AI used in **31%** of SMEs. Its definition is broader, and the figure is search-summary only ([OECD](https://www.oecd.org/en/publications/generative-ai-and-the-sme-workforce_2d08b99d-en.html) [129]).

Industry surveys report much higher use because they count any employee experimenting. The US Chamber's 2026 report finds **66%** of small businesses use AI, and **41% use six or more technology platforms**, up 9 points in a year ([US Chamber 2026](https://www.uschamber.com/technology/2026-empowering-small-business-report) [136]). Its methodology was not on the landing page. Salesforce, a vendor, surveyed 3,350 leaders of firms with 200 or fewer employees in 2024. It found 75% at least experimenting, and growing SMBs twice as likely as declining ones to have an integrated tech stack (66% vs 32%) ([Salesforce](https://www.salesforce.com/news/stories/smbs-ai-trends-2025/) [134]). That finding is correlational. McKinsey's 2026 survey reports larger organisations scaling AI agents rose from 27% to **40%**, while organisations under $1 billion in revenue stayed flat at **22%** ([McKinsey](https://www.mckinsey.com/capabilities/quantumblack/our-insights/the-state-of-ai) [132]). Every McKinsey figure is **search-summary only** because the pages timed out. "Smaller" in McKinsey's sense does not mean SMB.

Tool-sprawl figures come mainly from enterprise samples. Zylo, a vendor whose data comes from its own customers, reports a median SaaS spend of **$9,455 per employee** and **36% of licences unused** ([Zylo press release](https://zylo.com/news/2026-saas-management-index) [145]). Its 305-app average is search-only [144]. HBR's study of 137 users at three Fortune 500 firms found about **1,200 app toggles a day**, costing just under 4 hours a week, or about **9% of work time** ([HBR](https://hbr.org/2022/08/how-much-time-and-energy-do-we-waste-toggling-between-applications) [146]). The article is paywalled, so its numbers are search-summary only. Asana's 58–60% "work about work" is vendor, older and self-reported [148].

Barriers point to NEXUS AI's value proposition. Among EU firms that considered AI but did not use it, **70.89% cited lack of skills, 52.52% legal uncertainty and 48.83% data-protection concerns** [128]. Six in ten US small businesses fear compliance costs from a patchwork of state AI and privacy laws [136]. No verified source quantified cost as a barrier. India data is vendor-led and inconsistent (25% to 78%) [139][141]. The widely repeated "65.8% of 2,919 MSMEs" figure could not be traced to a publisher and should not be used.

## What could not be verified at the primary source

| Item | Status | What to do before print |
|---|---|---|
| Salesforce standard agent list, model choice, Trust Layer, masking "disabled for agents" [2]–[8] | Search summaries; developer docs returned 403 | Confirm on help.salesforce.com |
| Salesforce Agentforce data residency | Not found | Mark "not verified" |
| Microsoft Copilot Studio model list and Researcher details [17]–[19]; unit of the $30.00 M365 Copilot price [20] | Search-only / unit unstated | Check MS Learn and the licensing guide |
| HubSpot model providers; included credits per edition [12][13] | Search-only; third-party model list low confidence | Check the HubSpot KB |
| Make USD prices [27]–[30] | Official page didn't render prices; third parties conflict | Read make.com/pricing in a browser |
| n8n USD prices [32]; n8n embed/OEM licence terms | EUR only; licence docs page 404 | Check from a US locale; ask n8n |
| Gemini figures [45]–[47] | Read through a summarising fetcher, not verbatim; free-tier rate limits unpublished | Re-read the page manually |
| Provider and model behind the 18,111 / 4,716 measurement | Not recorded | State it in the book |
| Conference venues for CoT, Toolformer, HuggingGPT, Reflexion, AutoGen, MetaGPT, Voyager, Mialon, WebArena, τ-bench, ToolEmu, Self-RAG | General knowledge, not re-verified | Check the proceedings |
| Shavit et al. month (December 2023) [70] | Not in the extracted PDF | Confirm on openai.com |
| Feng et al. level names [71]; OWASP LLM06 content [91] | Not re-read | Read in full before quoting |
| PSD2 RTS Art. 5 wording [82]–[85] | Search excerpts / EBA Q&A; EUR-Lex blocked the fetcher | Check EUR-Lex manually |
| Landrock & Pedersen 1998 [86][87] | Secondary sources only; no DOI | Locate the journal record |
| OWASP Agentic per-item content and "least agency" [92][95]; existence of an "LLM Top 10 2026" | PDF not read | Read the OWASP PDF |
| Spotlighting technique names; full CaMeL author list [98][99] | Not captured | Check the papers |
| NIST AI RMF 1.0 [104]; 600-1 risk #1 name; AI RMF revision | Not fetched / regex miss / secondary | Fetch the NIST PDFs |
| Omnibus Reg. 2026/1744 and its dates [107]–[110]; original AI Act timeline [111] | Not on EUR-Lex; sources conflict on 2 Dec 2027 | Check the Official Journal |
| PostgreSQL CREATE POLICY [113]; RFC 6238 [121]; RFC 7636 [122]; RFC 9700 last ~30% [120] | Not fetched or partly read | Spot-check |
| McKinsey 2025 and 2026 [131]–[133]; OECD [129][130]; HBR numbers [146][147]; Zylo app counts [144]; Asana [148]–[150]; US Chamber 2025 [137][138]; India items [139]–[143] | Search-summary only | Read the primary pages or PDFs |
| BTOS exact rate for firms with 1–4 employees; Intuit QuickBooks survey | Not found / not researched | Download the BTOS size-class data |

## Conclusion

The external evidence supports a sharper positioning than "an AI agent platform for SMBs". Approval steps are now a commodity: Microsoft, Zapier, n8n, CrewAI and LangChain all ship them. The two editing-capable designs show that the market tolerates the approved payload drifting from the proposed one. NEXUS AI's distinctive claim is that execution is cryptographically held to what the human saw. That claim is best framed as importing PSD2 dynamic linking and GitHub stale-review dismissal into agent tool calls, rather than as an invention. OWASP's ASI09 and NIST's automation-bias risk imply a second argument: binding only helps if the approval UI resists rubber-stamping. The book should present approval UX as a security control, not a convenience.

The cost data changes the economic argument too. A full run costs cents or less on every model listed except Fable 5.2, roughly a third of a dollar per run. HubSpot's $0.50-per-resolution and Salesforce's $2-per-conversation list prices therefore sit far above the underlying inference cost. A self-hosted or bring-your-own-key product competes on transparency of that margin. Two dated facts will age the book quickly: the Gemini 3.6 Flash price doubles on 1 January 2027, and the AI Act's Annex III date moved to December 2027. Every price and deadline should carry an "as of 2026-12-08" stamp.

## References

All accessed 2026-12-08. Flags: **[search-only]** = from search-engine summaries, primary page not read; **[unverified]** = not fetched this session; **[third-party]** = not the vendor's own page; **[vendor]** = publisher sells in this market; "n.d." = no date shown on the page.

**A. Competitor products**
1. Agentforce Pricing. Salesforce. n.d. https://www.salesforce.com/agentforce/pricing/
2. Agentic enterprise announcement (Agentforce 360 press release). Salesforce. 2025-10-14. https://www.salesforce.com/news/press-releases/2025/10/14/agentic-enterprise-announcement/ [search-only]
3. Build and optimize agents with new Agentforce 360 features. Salesforce Developers Blog. 2025-10. https://developer.salesforce.com/blogs/2025/10/build-and-optimize-agents-with-new-agentforce-360-features [search-only]
4. Get to Know Agentforce Functionality. Salesforce Trailhead. n.d. https://trailhead.salesforce.com/content/learn/modules/introduction-to-agentforce/get-to-know-agentforce-functionality [search-only]
5. Get Started with Agentforce for Employees. Salesforce Trailhead. n.d. https://trailhead.salesforce.com/content/learn/modules/agentforce-for-employees-quick-look/get-started-with-agentforce-for-employees [search-only]
6. Agentforce Trust Layer. Salesforce Developers. n.d. https://developer.salesforce.com/docs/ai/agentforce/guide/trust.html [search-only; direct fetch returned 403]
7. Meet the Einstein Trust Layer. Salesforce Trailhead. n.d. https://trailhead.salesforce.com/content/learn/modules/the-einstein-trust-layer/meet-the-einstein-trust-layer [search-only]
8. Secure Agents with the Einstein Trust Layer. Salesforce Trailhead. n.d. https://trailhead.salesforce.com/content/learn/modules/conversational-marketing-fundamentals-for-marketing-cloud-next/secure-agents-with-the-einstein-trust-layer [search-only; date unknown]
9. Breeze AI Agents. HubSpot. n.d. https://www.hubspot.com/products/artificial-intelligence/breeze-ai-agents
10. HubSpot Credits. HubSpot. 2026. https://www.hubspot.com/products/artificial-intelligence/credits
11. HubSpot's Customer Agent and Prospecting Agent: now you pay when the task is complete. HubSpot. 2026 (updated 2026-04-13). https://www.hubspot.com/company-news/hubspots-customer-agent-and-prospecting-agent-now-you-pay-when-the-task-is-complete
12. HubSpot AI cloud infrastructure FAQ. HubSpot Knowledge Base. n.d. https://knowledge.hubspot.com/account-security/hubspot-ai-cloud-infrastructure-frequently-asked-questions [search-only]
13. Understand HubSpot credits and billing. HubSpot Knowledge Base. n.d. https://knowledge.hubspot.com/account-management/understand-hubspot-credits-and-billing [search-only]
14. Multistage and AI approvals in agent flows. Microsoft Learn. 2026 (updated 2026-10-15; prerelease documentation). https://learn.microsoft.com/en-us/microsoft-copilot-studio/flows-advanced-approvals
15. Request information from human review. Microsoft Learn. n.d. https://learn.microsoft.com/en-us/microsoft-copilot-studio/flows-request-for-information [search-only]
16. Agent 365 data residency, protection and compliance. Microsoft Learn. 2026 (updated 2026-10-21). https://learn.microsoft.com/en-us/microsoft-agent-365/admin/data-residency-protection-compliance
17. Researcher FAQ. Microsoft Learn. n.d. https://learn.microsoft.com/en-us/microsoft-365/copilot/faq-researcher [search-only]
18. Select an agent model. Microsoft Learn. n.d. https://learn.microsoft.com/en-us/microsoft-copilot-studio/authoring-select-agent-model [search-only]
19. Anthropic joins the multi-model lineup in Microsoft Copilot Studio. Microsoft. n.d. https://www.microsoft.com/microsoft-copilot/blog/copilot-studio/anthropic-joins-the-multi-model-lineup-in-microsoft-copilot-studio [search-only]
20. Copilot Studio pricing. Microsoft. n.d. https://www.microsoft.com/en-us/microsoft-365-copilot/pricing/copilot-studio
21. Microsoft offers in-country data processing to 15 countries for Microsoft 365 Copilot. Microsoft 365 Blog. 2025-11-04. https://www.microsoft.com/en-us/microsoft-365/blog/2025/11/04/microsoft-offers-in-country-data-processing-to-15-countries-to-strengthen-sovereign-controls-for-microsoft-365-copilot/ [search-only]
22. Zapier Pricing. Zapier. n.d. https://zapier.com/pricing
23. Zapier Agents is now AI by Zapier. Zapier Blog. n.d. https://zapier.com/blog/zapier-agents-is-now-ai-by-zapier/
24. Human in the loop. Zapier Blog. 2025 (updated 2026-10). https://zapier.com/blog/human-in-the-loop/
25. Make Pricing. Make. n.d. https://www.make.com/en/pricing [USD prices not rendered]
26. Make AI Agents. Make. n.d. https://www.make.com/en/ai-agents
27. Make.com pricing. Zapier Blog. n.d. https://zapier.com/blog/make-com-pricing/ [third-party; unverified]
28. Make.com pricing. Lindy. n.d. https://www.lindy.ai/blog/make-com-pricing [third-party; unverified]
29. Make pricing. Emergent. n.d. https://emergent.sh/learn/make-pricing [third-party; unverified]
30. Make (formerly Integromat) pricing. G2. 2026 (updated 2026-04-22). https://www.g2.com/products/make-formerly-integromat/pricing [third-party; unverified]
31. LICENSE.md (Sustainable Use License). n8n-io/n8n, GitHub. n.d. https://raw.githubusercontent.com/n8n-io/n8n/master/LICENSE.md
32. n8n Pricing. n8n. n.d. https://n8n.io/pricing/ [EUR only]
33. Human-in-the-loop for AI tool calls. n8n Docs. n.d. https://docs.n8n.io/advanced-ai/human-in-the-loop-tools/
34. crewAI (repository README). crewAIInc, GitHub. n.d. https://github.com/crewAIInc/crewAI
35. Memory. CrewAI Docs. n.d. https://docs.crewai.com/en/concepts/memory
36. Human input on execution. CrewAI Docs. n.d. https://docs.crewai.com/en/learn/human-input-on-execution
37. Human-in-the-loop (AMP). CrewAI Platform Docs. n.d. https://docs-platform.crewai.com/platform/en/guides/human-in-the-loop
38. CrewAI Pricing. CrewAI. n.d. https://www.crewai.com/pricing
39. langgraph (repository README). langchain-ai, GitHub. n.d. https://github.com/langchain-ai/langgraph
40. Interrupts. LangGraph Docs (LangChain). n.d. https://docs.langchain.com/oss/python/langgraph/interrupts
41. Human-in-the-loop. LangChain Docs. n.d. https://docs.langchain.com/oss/python/langchain/human-in-the-loop
42. LangChain / LangSmith Pricing. LangChain. n.d. https://www.langchain.com/pricing

**B. Model API pricing**

43. Pricing. Anthropic (Claude Docs). n.d. https://platform.claude.com/docs/en/about-claude/pricing
44. Models overview. Anthropic (Claude Docs). n.d. https://platform.claude.com/docs/en/about-claude/models/overview
45. Gemini API pricing. Google (redirects from ai.google.dev). n.d. https://aistudio.google.com/docs/pricing [read via summarising fetcher; not verbatim]
46. Gemini models. Google. n.d. https://aistudio.google.com/docs/models [read via summarising fetcher]
47. Rate limits. Google. n.d. https://aistudio.google.com/docs/rate-limits [read via summarising fetcher]
48. Gemini API Additional Terms of Service. Google. 2026 (effective 2026-03-23). https://aistudio.google.com/docs/terms

**C. Agentic AI literature, oversight and prior art**

49. Wei, J., Wang, X., Schuurmans, D., Bosma, M., et al. Chain-of-Thought Prompting Elicits Reasoning in Large Language Models. arXiv:2201.11903. 2022. https://arxiv.org/abs/2201.11903 [venue NeurIPS 2022 not re-verified]
50. Yao, S., Zhao, J., Yu, D., Du, N., et al. ReAct: Synergizing Reasoning and Acting in Language Models. arXiv:2210.03629 (ICLR 2023). 2022. https://arxiv.org/abs/2210.03629
51. Yao, S., Yu, D., Zhao, J., Shafran, I., et al. Tree of Thoughts: Deliberate Problem Solving with Large Language Models. arXiv:2305.10601 (NeurIPS 2023). 2023. https://arxiv.org/abs/2305.10601
52. Schick, T., Dwivedi-Yu, J., Dessì, R., Raileanu, R., et al. Toolformer: Language Models Can Teach Themselves to Use Tools. arXiv:2302.04761. 2023. https://arxiv.org/abs/2302.04761 [venue not re-verified]
53. Shen, Y., Song, K., Tan, X., Li, D., et al. HuggingGPT: Solving AI Tasks with ChatGPT and its Friends in Hugging Face. arXiv:2303.17580. 2023. https://arxiv.org/abs/2303.17580 [venue not re-verified]
54. Park, J. S., O'Brien, J. C., Cai, C. J., Morris, M. R., Liang, P., Bernstein, M. S. Generative Agents: Interactive Simulacra of Human Behavior. UIST '23, ACM. 2023. https://arxiv.org/abs/2304.03442 ; https://doi.org/10.1145/3586183.3606763
55. Packer, C., Wooders, S., Lin, K., Fang, V., et al. MemGPT: Towards LLMs as Operating Systems. arXiv:2310.08560 (preprint). 2023. https://arxiv.org/abs/2310.08560
56. Shinn, N., Cassano, F., Berman, E., Gopinath, A., et al. Reflexion: Language Agents with Verbal Reinforcement Learning. arXiv:2303.11366. 2023. https://arxiv.org/abs/2303.11366 [venue not re-verified]
57. Wu, Q., Bansal, G., Zhang, J., Wu, Y., et al. AutoGen: Enabling Next-Gen LLM Applications via Multi-Agent Conversation. arXiv:2308.08155. 2023. https://arxiv.org/abs/2308.08155 [venue not re-verified]
58. Hong, S., Zhuge, M., Chen, J., Zheng, X., et al. MetaGPT: Meta Programming for A Multi-Agent Collaborative Framework. arXiv:2308.00352. 2023. https://arxiv.org/abs/2308.00352 [venue not re-verified]
59. Li, G., Hammoud, H. A. A. K., Itani, H., Khizbullin, D., Ghanem, B. CAMEL: Communicative Agents for "Mind" Exploration of Large Language Model Society. arXiv:2303.17760 (NeurIPS 2023). 2023. https://arxiv.org/abs/2303.17760
60. Wang, G., Xie, Y., Jiang, Y., Mandlekar, A., et al. Voyager: An Open-Ended Embodied Agent with Large Language Models. arXiv:2305.16291. 2023. https://arxiv.org/abs/2305.16291 [venue not re-verified]
61. Wang, L., Ma, C., Feng, X., Zhang, Z., et al. A Survey on Large Language Model based Autonomous Agents. Frontiers of Computer Science. 2024. https://arxiv.org/abs/2308.11432 ; https://doi.org/10.1007/s11704-024-40231-1
62. Xi, Z., Chen, W., Guo, X., He, W., et al. The Rise and Potential of Large Language Model Based Agents: A Survey. Science China Information Sciences. 2025. https://arxiv.org/abs/2309.07864 ; https://doi.org/10.1007/s11432-024-4222-0
63. Mialon, G., Dessì, R., Lomeli, M., Nalmpantis, C., et al. Augmented Language Models: a Survey. arXiv:2302.07842. 2023. https://arxiv.org/abs/2302.07842 [venue not re-verified]
64. Schluntz, E., Zhang, B. Building effective agents. Anthropic. 2024-12-19. https://www.anthropic.com/research/building-effective-agents
65. Liu, X., Yu, H., Zhang, H., Xu, Y., et al. AgentBench: Evaluating LLMs as Agents. arXiv:2308.03688 (ICLR 2024). 2023. https://arxiv.org/abs/2308.03688
66. Zhou, S., Xu, F. F., Zhu, H., Zhou, X., et al. WebArena: A Realistic Web Environment for Building Autonomous Agents. arXiv:2307.13854. 2023. https://arxiv.org/abs/2307.13854 [venue not re-verified]
67. Jimenez, C. E., Yang, J., Wettig, A., Yao, S., et al. SWE-bench: Can Language Models Resolve Real-World GitHub Issues? arXiv:2310.06770 (ICLR 2024). 2023. https://arxiv.org/abs/2310.06770
68. Yao, S., Shinn, N., Razavi, P., Narasimhan, K. τ-bench: A Benchmark for Tool-Agent-User Interaction in Real-World Domains. arXiv:2406.12045. 2024. https://arxiv.org/abs/2406.12045 [venue not re-verified]
69. Kapoor, S., Stroebl, B., Siegel, Z. S., Nadgir, N., Narayanan, A. AI Agents That Matter. arXiv:2407.01502. 2024. https://arxiv.org/abs/2407.01502
70. Shavit, Y., Agarwal, S., Brundage, M., Adler, S., O'Keefe, C., et al. Practices for Governing Agentic AI Systems. OpenAI white paper. 2023 (month from general knowledge). https://cdn.openai.com/papers/practices-for-governing-agentic-ai-systems.pdf
71. Feng, K. J. K., McDonald, D. W., Zhang, A. X. Levels of Autonomy for AI Agents. arXiv:2506.12469 (Knight First Amendment Institute essay series). 2025. https://arxiv.org/abs/2506.12469 [level names not re-verified]
72. Mitchell, M., Ghosh, A., Luccioni, A. S., Pistilli, G. Fully Autonomous AI Agents Should Not be Developed. arXiv:2502.02649. 2025. https://arxiv.org/abs/2502.02649
73. Chan, A., Ezell, C., Kaufmann, M., Wei, K., et al. Visibility into AI Agents. arXiv:2401.13138 (ACM FAccT 2024). 2024. https://arxiv.org/abs/2401.13138
74. Ruan, Y., Dong, H., Wang, A., Pitis, S., et al. Identifying the Risks of LM Agents with an LM-Emulated Sandbox (ToolEmu). arXiv:2309.15817. 2023. https://arxiv.org/abs/2309.15817 [venue not re-verified]
75. Model Context Protocol Specification, version 2025-06-18 (Security and Trust & Safety). Model Context Protocol. 2025. https://modelcontextprotocol.io/specification/2025-06-18
76. Model Context Protocol Specification 2025-06-18: Tools. Model Context Protocol. 2025. https://modelcontextprotocol.io/specification/2025-06-18/server/tools
77. Gao, T., Yen, H., Yu, J., Chen, D. Enabling Large Language Models to Generate Text with Citations (ALCE). arXiv:2305.14627 (EMNLP 2023). 2023. https://arxiv.org/abs/2305.14627
78. Liu, N. F., Zhang, T., Liang, P. Evaluating Verifiability in Generative Search Engines. arXiv:2304.09848 (Findings of EMNLP 2023). 2023. https://arxiv.org/abs/2304.09848
79. Min, S., Krishna, K., Lyu, X., Lewis, M., et al. FActScore: Fine-grained Atomic Evaluation of Factual Precision in Long Form Text Generation. arXiv:2305.14251 (EMNLP 2023). 2023. https://arxiv.org/abs/2305.14251
80. Gao, L., Dai, Z., Pasupat, P., Chen, A., et al. RARR: Researching and Revising What Language Models Say, Using Language Models. arXiv:2210.08726 (ACL 2023). 2022. https://arxiv.org/abs/2210.08726
81. Asai, A., Wu, Z., Wang, Y., Sil, A., Hajishirzi, H. Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection. arXiv:2310.11511. 2023. https://arxiv.org/abs/2310.11511 [venue not re-verified]
82. Commission Delegated Regulation (EU) 2018/389 (RTS on strong customer authentication), Art. 5 "Dynamic linking". European Union (EUR-Lex). 2018 (consolidated, amended by 2022/2360). https://eur-lex.europa.eu/eli/reg_del/2018/389/oj [partial: verbatim text not fetched, bot-blocked]
83. Regulation (EU) 2018/389, Article 5. legislation.gov.uk. 2018. https://www.legislation.gov.uk/eur/2018/389/article/5 [partial: not fetched, bot-blocked]
84. Single Rulebook Q&A 2019_4556. European Banking Authority. 2019. https://eba.europa.eu/single-rule-book-qa/qna/view/publicId/2019_4556 [search excerpts]
85. Single Rulebook Q&A 2020_5133. European Banking Authority. 2020. https://www.eba.europa.eu/single-rule-book-qa/qna/view/publicId/2020_5133 [search excerpts]
86. Landrock, P., Pedersen, T. P. WYSIWYS? — What you see is what you sign? Information Security Technical Report 3(2), 55–61. 1998. Cited via https://en.wikipedia.org/wiki/WYSIWYS [secondary-verified only; no DOI found]
87. Exploring the WYSIWYS concept: what you see is what you sign. Cryptomathic. n.d. https://cryptomathic.com/blog/exploring-the-wysiwys-concept-what-you-see-is-what-you-sign [secondary]
88. Two-person integrity (glossary, from CNSSI 4009-2022). NIST CSRC. 2022. https://csrc.nist.gov/glossary/term/two_person_integrity
89. About protected branches. GitHub Docs. n.d. https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches

**D. Security and governance**

90. OWASP Top 10 for LLM Applications 2025. OWASP GenAI Security Project. 2025. https://genai.owasp.org/llm-top-10/
91. LLM06:2025 Excessive Agency. OWASP GenAI Security Project. 2025. https://genai.owasp.org/llmrisk/llm062025-excessive-agency/ [page reachable; content not extracted]
92. OWASP Top 10 for Agentic Applications for 2026 (resource page). OWASP GenAI Security Project. 2025. https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications-for-2026 [PDF not read]
93. OWASP Top 10 for Agentic Applications: the benchmark for agentic security in the age of autonomous AI. OWASP GenAI Security Project. 2025-12-09. https://genai.owasp.org/2025/12/09/owasp-top-10-for-agentic-applications-the-benchmark-for-agentic-security-in-the-age-of-autonomous-ai/
94. Agentic Security Initiative. OWASP GenAI Security Project. n.d. https://genai.owasp.org/initiatives/agentic-security-initiative/
95. OWASP AI agent risk list (news coverage). TechRepublic. n.d. https://www.techrepublic.com/article/news-owasp-ai-agent-risk-list/ [secondary; "least agency" wording unverified at OWASP]
96. Perez, F., Ribeiro, I. Ignore Previous Prompt: Attack Techniques For Language Models. arXiv:2211.09527 (NeurIPS 2022 ML Safety Workshop). 2022. https://arxiv.org/abs/2211.09527
97. Greshake, K., et al. Not what you've signed up for: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection. arXiv:2302.12173. 2023. https://arxiv.org/abs/2302.12173
98. Hines, K., Lopez, G., Hall, M., Zarfati, F., Zunger, Y., Kiciman, E. Defending Against Indirect Prompt Injection Attacks With Spotlighting. arXiv:2403.14720. 2024. https://arxiv.org/abs/2403.14720 [technique names unverified]
99. Debenedetti, E., et al. Defeating Prompt Injections by Design (CaMeL). arXiv:2503.18813. 2025. https://arxiv.org/abs/2503.18813 [full author list not captured]
100. Willison, S. The Dual LLM pattern for building AI assistants that can resist prompt injection. simonwillison.net. 2023-04-25 (updated 2025-04-11). https://simonwillison.net/2023/Apr/25/dual-llm-pattern/
101. Willison, S. CaMeL offers a promising new direction for mitigating prompt injection attacks. simonwillison.net. 2025-04-11. https://simonwillison.net/2025/Apr/11/camel/
102. Artificial Intelligence Risk Management Framework: Generative Artificial Intelligence Profile (publication page). NIST. 2024. https://www.nist.gov/publications/artificial-intelligence-risk-management-framework-generative-artificial-intelligence
103. NIST AI 600-1: Artificial Intelligence Risk Management Framework: Generative Artificial Intelligence Profile. NIST. 2024-07. https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf (DOI 10.6028/NIST.AI.600-1)
104. NIST AI 100-1: Artificial Intelligence Risk Management Framework (AI RMF 1.0). NIST. 2023-01. https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf [unverified: not fetched]
105. EU AI Act, Article 14: Human Oversight. AI Act Explorer (Future of Life Institute). n.d. https://artificialintelligenceact.eu/article/14/
106. EU AI Act, Article 50: Transparency Obligations. AI Act Explorer. n.d. https://artificialintelligenceact.eu/article/50/
107. Digital Omnibus on AI (Regulation (EU) 2026/1744). AI Act Explorer. 2026. https://artificialintelligenceact.eu/ai-act-explorer/digital-omnibus/ [not verified on EUR-Lex]
108. EU AI Act high-risk delay and Article 50 transparency. Usercentrics. 2026. https://usercentrics.com/knowledge-hub/eu-ai-act-high-risk-delay-article-50-transparency-consent/ [secondary]
109. EU AI Act Omnibus agreement: postponed high-risk deadlines and other key changes. Gibson Dunn. 2026. https://www.gibsondunn.com/eu-ai-act-omnibus-agreement-postponed-high-risk-deadlines-and-other-key-changes/ [secondary]
110. EU AI Act deadlines after the Digital Omnibus. Technology.org. 2026-10-13. https://www.technology.org/2026/10/13/eu-ai-act-deadlines-after-the-digital-omnibus-what-applies-from-december-2026-to-august-2028/ [secondary]
111. Regulation (EU) 2024/1689 (Artificial Intelligence Act). European Union (EUR-Lex). 2024. https://eur-lex.europa.eu/eli/reg/2024/1689/oj [timeline unverified this session]
112. 5.10 Row Security Policies. PostgreSQL Global Development Group (docs, current = v19). n.d. https://www.postgresql.org/docs/current/ddl-rowsecurity.html
113. CREATE POLICY. PostgreSQL Global Development Group. n.d. https://www.postgresql.org/docs/current/sql-createpolicy.html [unverified: not fetched]
114. Row-level security recommendations (Implementing managed PostgreSQL for multi-tenant SaaS applications on AWS). AWS Prescriptive Guidance. n.d. https://docs.aws.amazon.com/prescriptive-guidance/latest/saas-multitenant-managed-postgresql/rls.html
115. Decision matrix (multi-tenant managed PostgreSQL). AWS Prescriptive Guidance. n.d. https://docs.aws.amazon.com/prescriptive-guidance/latest/saas-multitenant-managed-postgresql/matrix.html
116. Multi-tenant data isolation with PostgreSQL Row Level Security. AWS Database Blog. n.d. https://aws.amazon.com/blogs/database/multi-tenant-data-isolation-with-postgresql-row-level-security/
117. Enforce row-level security with the RDS Data API. AWS Database Blog. n.d. https://aws.amazon.com/blogs/database/enforce-row-level-security-with-the-rds-data-api
118. Server-Side Request Forgery Prevention Cheat Sheet. OWASP Cheat Sheet Series. n.d. https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html
119. Password Storage Cheat Sheet. OWASP Cheat Sheet Series. n.d. https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html
120. RFC 9700: Best Current Practice for OAuth 2.0 Security (BCP 240). IETF / RFC Editor. 2025-01. https://www.rfc-editor.org/rfc/rfc9700.html [about 70% read]
121. M'Raihi, D., et al. RFC 6238: TOTP: Time-Based One-Time Password Algorithm. IETF / RFC Editor. 2011-05. https://www.rfc-editor.org/rfc/rfc6238.html [unverified: not fetched]
122. Sakimura, N., Bradley, J., Agarwal, N. RFC 7636: Proof Key for Code Exchange by OAuth Public Clients. IETF / RFC Editor. 2015-09. https://www.rfc-editor.org/rfc/rfc7636.html [unverified: not fetched]

**E. SMB AI adoption and tool sprawl**

123. Grundy, A., Breaux, C., Khatiwoda, D. Large Firms With at Least 20 Employees Biggest AI Users. US Census Bureau (America Counts; BTOS). 2026-05-26. https://census.gov/library/stories/2026/05/ai-use-businesses.html
124. Monitoring AI Adoption in the U.S. Economy (FEDS Note). Federal Reserve Board. 2026-04-03. https://www.federalreserve.gov/econres/notes/feds-notes/monitoring-ai-adoption-in-the-u-s-economy-20260403.html [not read]
125. The Microstructure of AI Diffusion (CES-WP-26-25). US Census Bureau, Center for Economic Studies. 2026. https://www.census.gov/library/working-papers/2026/adrm/CES-WP-26-25.html [not read]
126. AI adoption in business grows steadily but unevenly. Federal Reserve Bank of Minneapolis. 2026. https://www.minneapolisfed.org/article/2026/ai-adoption-in-business-grows-steadily-but-unevenly [search-only]
127. Use of AI in enterprises (news release). Eurostat. 2025-12-11. https://ec.europa.eu/eurostat/web/products-eurostat-news/w/ddn-20251211-2
128. Use of artificial intelligence in enterprises (Statistics Explained). Eurostat. 2025 (data extracted Dec 2025). https://ec.europa.eu/eurostat/statistics-explained/index.php?title=Use_of_artificial_intelligence_in_enterprises
129. Generative AI and the SME Workforce. OECD. 2025. https://www.oecd.org/en/publications/generative-ai-and-the-sme-workforce_2d08b99d-en.html [search-only]
130. 2024 OECD Survey on Generative AI and the SME Workforce (project page). OECD. 2024. https://www.oecd.org/en/about/projects/2024-oecd-survey-on-generative-ai-and-the-sme-workforce.html [search-only]
131. The state of AI in 2026: On the road to ROI (PDF). McKinsey & Company (QuantumBlack). 2026-08. https://www.mckinsey.com/~/media/mckinsey/business%20functions/quantumblack/our%20insights/the%20state%20of%20ai/the-state-of-ai-in-2026-on-the-road-to-roi-aug-2026.pdf [search-only]
132. The state of AI. McKinsey & Company. 2026. https://www.mckinsey.com/capabilities/quantumblack/our-insights/the-state-of-ai [search-only]
133. The state of AI in 2025: Agents, innovation, and transformation. McKinsey & Company. 2025-11. https://www.mckinsey.com/capabilities/quantumblack/our-insights/the-state-of-ai-2025 [search-only]
134. SMBs AI trends 2025 (Small & Medium Business Trends Report, 6th ed., newsroom summary). Salesforce. 2024-12-04. https://www.salesforce.com/news/stories/smbs-ai-trends-2025/ [vendor]
135. Small & Medium Business Trends Report, 6th Edition (PDF). Salesforce. 2024. https://www.salesforce.com/en-us/wp-content/uploads/sites/4/documents/resources/smb-trends-report-6th-edition_Salesforce.pdf [vendor; PDF not read]
136. 2026 Empowering Small Business Report. US Chamber of Commerce Technology Engagement Center. 2026-10-02. https://www.uschamber.com/technology/2026-empowering-small-business-report [methodology not on page]
137. U.S. Chamber's latest Empowering Small Business report shows majority of businesses in all 50 states are embracing AI. US Chamber of Commerce. 2025-08-18. https://www.uschamber.com/technology/artificial-intelligence/u-s-chambers-latest-empowering-small-business-report-shows-majority-of-businesses-in-all-50-states-are-embracing-ai [search-only]
138. Empowering Small Business Report 2025 (PDF). US Chamber of Commerce. 2025. https://www.uschamber.com/assets/documents/Empowering-Small-Business-Report-2025.pdf [search-only]
139. 78% of Indian SMBs leverage AI for business success: Salesforce report. IndiaAI (MeitY). n.d. https://indiaai.gov.in/article/78-of-indian-smbs-leverage-ai-for-business-success-salesforce-report [search-only; vendor data]
140. India SMBs AI adoption (LinkedIn research). Business Standard. 2025-11. https://www.business-standard.com/amp/industry/news/india-smbs-ai-adoption-linkedin-research-2025-125111301671_1.html [search-only; vendor data]
141. Over 57% of MSMEs view AI as a vital scale driver; 25% already deploy AI tools. CXOToday (Vi Business study). n.d. https://cxotoday.com/startups-smes/over-57-of-msmes-view-ai-as-a-vital-scale-driver-25-already-deploy-ai-tools/ [search-only; vendor data]
142. Transforming Small Businesses. World Economic Forum (hosted by Office of the Principal Scientific Adviser, India). 2025. https://psa.gov.in/CMS/web/sites/default/files/publication/WEF_Transforming_Small_Businesses_2025.pdf [not read]
143. Enablement of AI for MSME (whitepaper). NASSCOM. n.d. https://www.nasscom.in/ai/ai-enablement/pdf/enablement-of-ai-for-msme-whitepaper.pdf [not read]
144. 2026 SaaS Management Index. Zylo. 2026-01-29. https://zylo.com/2026-saas-management-index [vendor; app counts search-only]
145. 2026 SaaS Management Index (press release). Zylo. 2026-01-29. https://zylo.com/news/2026-saas-management-index [vendor]
146. Murty, R. N., Dadlani, S., Das, R. B. How Much Time and Energy Do We Waste Toggling Between Applications? Harvard Business Review. 2022-08-29. https://hbr.org/2022/08/how-much-time-and-energy-do-we-waste-toggling-between-applications [paywalled; figures search-only]
147. How Much Time and Energy Do We Waste Toggling Between Applications? (abstract, H0777V). HBR Store. 2022. https://store.hbr.org/product/how-much-time-and-energy-do-we-waste-toggling-between-applications/H0777V [search-only]
148. Anatomy of Work Index. Asana. n.d. https://asana.com/resources/anatomy-of-work-index [vendor; search-only]
149. Anatomy of Work 2021 summary. Asana. 2021. https://asana.com/resources/anatomy-of-work-summary.md [vendor; search-only]
150. Asana Anatomy of Work Index 2022 (press release). Business Wire. 2022-04-05. https://www.businesswire.com/news/home/20220405005399/en [vendor; search-only]
