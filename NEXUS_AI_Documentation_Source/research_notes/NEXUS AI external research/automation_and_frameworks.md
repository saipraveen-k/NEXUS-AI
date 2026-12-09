# Automation Platforms and Agent Frameworks: Zapier, Make, n8n, CrewAI, LangGraph/LangChain (state as of 2026-12-08)

All sources accessed 2026-12-08 unless otherwise stated. Fetches were made with an automated fetch tool that converts pages to text; content rendered only by client-side JavaScript (e.g. price sliders) may be missing, which is noted where it applies. No source fetched for any of the five products documented approval bound to a cryptographic hash of the action payload. This was searched for and is recorded as a gap, not stated as a fact.

## Q1. What each one is and how it is licensed

### Takeaway
Zapier and Make are proprietary hosted SaaS. n8n is "fair-code": its source is available under the Sustainable Use License, with Enterprise-licensed `.ee` files and a cloud SaaS on top. CrewAI and LangGraph are MIT-licensed Python frameworks, each with a commercial managed or enterprise platform (CrewAI AMP; LangSmith with Agent Server / Deployment).

### Cited Findings
**Zapier**
- Proprietary hosted SaaS with Free, Pro, Team and Enterprise plans. Free is limited to two-step Zaps. Pro and Team allow unlimited multi-step Zaps. Team includes 25 seats and Enterprise unlimited seats. — [Zapier pricing](https://zapier.com/pricing)
- Zapier Agents has been folded into "AI by Zapier". Every Agents capability "now lives inside a single AI step in the Zap editor", so agents run as a step inside a Zap rather than as a standalone product. The post itself shows no publication date. — [Zapier blog: Zapier Agents is now AI by Zapier](https://zapier.com/blog/zapier-agents-is-now-ai-by-zapier/)
- Before that change, agents were created at agents.zapier.com and published to activate them. On Enterprise accounts an admin or owner had to enable access first. This is help-centre content and may predate the consolidation. — [Zapier Help: Create agents](https://help.zapier.com/hc/en-us/sections/33250012887693-Create-agents)

**Make (make.com)**
- Proprietary hosted SaaS with Free, Core, Pro, Teams and Enterprise tiers, billed in credits. — [Make pricing](https://www.make.com/en/pricing)
- Make AI Agents are built and run in Make's visual scenario builder. The FAQ says they "can reason, choose what to do next, and trigger real workflows". The page also mentions Make Grid (a visual map of scenarios, apps and agents) and an MCP server product, without details. — [Make AI Agents](https://www.make.com/en/ai-agents)

**n8n**
- Source-available ("fair-code"). Most code is under the Sustainable Use License: "You may use or modify the software only for your own internal business purposes…". Distribution is allowed "only if you do so free of charge for non-commercial purposes". — [n8n LICENSE.md](https://raw.githubusercontent.com/n8n-io/n8n/master/LICENSE.md)
- Files with ".ee." in the filename or ".ee" in the directory name fall outside the Sustainable Use License. Access to them requires "a valid n8n Enterprise License". — [n8n LICENSE.md](https://raw.githubusercontent.com/n8n-io/n8n/master/LICENSE.md)
- Offered as n8n Cloud (Starter, Pro), self-hosted Business, Enterprise (cloud or self-hosted), and a free self-hosted Community Edition. The pricing page says: "A standard, self-hosted version of n8n is available on GitHub." — [n8n pricing](https://n8n.io/pricing/)
- The docs URL `docs.n8n.io/sustainable-use-license/` returned "Page Not Found" on 2026-12-08. The licence facts above come from the GitHub LICENSE.md. — [docs.n8n.io (404)](https://docs.n8n.io/sustainable-use-license/)

**CrewAI**
- MIT-licensed open-source Python framework, about 61.6k GitHub stars on 2026-12-08. The FAQ describes it as "a standalone Python framework with its own primitives". — [crewAIInc/crewAI GitHub](https://github.com/crewAIInc/crewAI)
- It has two primitives. Crews are "Teams of AI agents with true autonomy and agency…". Flows are "Production-ready, event-driven workflows that deliver precise control…". The two can be combined. — [crewAIInc/crewAI GitHub](https://github.com/crewAIInc/crewAI)
- CrewAI AMP is "a commercial control plane around CrewAI" that adds managed deployment, observability, governance, security and enterprise support. — [crewAIInc/crewAI GitHub](https://github.com/crewAIInc/crewAI)

**LangGraph / LangChain**
- LangGraph is MIT-licensed, with about 46.0k GitHub stars on 2026-12-08. The repo page did not show the latest release version or date. — [langchain-ai/langgraph GitHub](https://github.com/langchain-ai/langgraph)
- The README lists durable execution, human-in-the-loop, short- and long-term memory, and "Production-ready deployment". Deployment links to LangSmith Deployment, which is described as helping teams "Deploy and scale agents effortlessly" for "long-running, stateful workflows". — [langchain-ai/langgraph GitHub](https://github.com/langchain-ai/langgraph)
- The commercial side is LangSmith (Developer, Plus and Enterprise plans), which includes "Agent Server" (the former LangGraph Platform / LangSmith Deployment naming), "Engine" and "Fleet". — [LangChain pricing](https://www.langchain.com/pricing)

### Inferences
- The naming has changed recently. In 2026, LangChain's pricing page uses "Agent Server" for what earlier material called LangGraph Platform or LangSmith Deployment, and Zapier has merged "Agents" into "AI by Zapier". A book table should use the 2026 names and mention the old ones.
- n8n's licence matters for a multi-tenant comparison. The "internal business purposes" clause restricts offering n8n itself as a service to third parties unless you hold a separate commercial licence. That last point is an inference from the licence text; I did not find an n8n page that confirms it.

### Gaps
- n8n's embed/OEM licence terms were not fetched, because the docs licence page returned 404.
- The current LangGraph and CrewAI release versions and dates were not visible on the GitHub pages fetched.
- No date was visible on the Zapier "Agents is now AI by Zapier" post.

## Q2. Agent features: tool use, multi-agent / delegation, memory, supported models

### Takeaway
All five support LLM tool calling. CrewAI (Crews) and LangGraph are explicitly built for multi-agent or stateful graphs. CrewAI and LangGraph have documented memory systems. In the sources fetched, Zapier's and Make's agents rely on knowledge sources and business context rather than a documented memory subsystem.

### Cited Findings
**Zapier (AI by Zapier, formerly Zapier Agents)**
- Tools are added through a picker inside the AI step. The AI can detect which tools a task needs and add them, and users can edit the selection. — [Zapier blog](https://zapier.com/blog/zapier-agents-is-now-ai-by-zapier/)
- Models are chosen as a Standard, Advanced or Premium tier, or by naming a specific model. The post says "Agents didn't let you pick; now you control cost and capability per step." — [Zapier blog](https://zapier.com/blog/zapier-agents-is-now-ai-by-zapier/)
- The pricing page lists AI by Zapier step model tiers as Standard, BYOM, Advanced and Premium, plus per-tool-call pricing. Enterprise offers "Bring Your Own Model" via AWS Bedrock. — [Zapier pricing](https://zapier.com/pricing)
- Knowledge sources can be files (CSV, PDF, DOCX, TXT, up to 100MB) and certain apps. Up to 75,000 rows or records sync per account. This comes from help-centre material that may describe the pre-consolidation Agents product. — [Zapier Help](https://help.zapier.com/hc/en-us/articles/24393442652557)
- The AI step can reference knowledge sources, but HubSpot, Asana, Zendesk, Zoom and Jira are "not supported yet". The post does not mention memory. — [Zapier blog](https://zapier.com/blog/zapier-agents-is-now-ai-by-zapier/)

**Make**
- Make cites 3,500+ pre-built integrations (3,000+ elsewhere on the same page) and custom integrations for "anything with an API". It says you can connect "the latest AI models" but does not name providers. — [Make AI Agents](https://www.make.com/en/ai-agents)
- Agents are reusable across workflows. A "Reasoning panel" on the canvas shows each decision step by step. No memory feature is described on the page. — [Make AI Agents](https://www.make.com/en/ai-agents)

**n8n**
- n8n has an AI Agent node with tool sub-nodes, and human review can be enabled per tool. — [n8n docs: Human-in-the-loop for AI tool calls](https://docs.n8n.io/advanced-ai/human-in-the-loop-tools/)
- Cloud plans include "AI models without API keys" (Starter) and AI Assistant credits: 1,600 per month on Starter and up to 9,600 per month on Pro. — [n8n pricing](https://n8n.io/pricing/)

**CrewAI**
- Multi-agent work uses role-based Crews, and Flows provide event-driven control. — [crewAIInc/crewAI GitHub](https://github.com/crewAIInc/crewAI)
- Memory is now one unified `Memory` class, "a single `Memory` class that replaces separate short-term, long-term, entity, and external memory types". It is organised as a hierarchical scope tree (MemoryScope, MemorySlice). Recall weighs semantic similarity, recency and importance, at shallow (vector-only) or deep (LLM-assisted) depth. — [CrewAI docs: Memory](https://docs.crewai.com/en/concepts/memory)
- Memory is stored in LanceDB under `./.crewai/memory` by default. Storage is pluggable through a `StorageBackend` protocol; the docs name `MongoDBStorageBackend` as a production option. The default embedder is OpenAI `text-embedding-3-large` (3072 dimensions). Supported embedders also include Ollama, Azure OpenAI, Google, Cohere, VoyageAI, Bedrock, Hugging Face, Jina, WatsonX and others. — [CrewAI docs: Memory](https://docs.crewai.com/en/concepts/memory)
- On models, the README says it "supports using various LLMs through a variety of connection options". OpenAI is the default, and local models are supported through Ollama and LM Studio. The memory docs show OpenAI, Anthropic, Gemini and Ollama with a `provider/model` string. — [crewAIInc/crewAI GitHub](https://github.com/crewAIInc/crewAI); [CrewAI docs: Memory](https://docs.crewai.com/en/concepts/memory)

**LangGraph / LangChain**
- The README lists "Durable execution": "Build agents that persist through failures and can run for extended periods". It also describes short-term working memory and long-term memory. — [langchain-ai/langgraph GitHub](https://github.com/langchain-ai/langgraph)
- State is persisted by a checkpointer and keyed by `thread_id`. The docs advise "use a durable checkpointer in production". — [LangGraph docs: Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)

### Inferences
- In the sources fetched, Zapier and Make describe agent capability mainly as tool and app reach plus knowledge or business context. CrewAI and LangGraph document explicit state and memory primitives that a developer controls.

### Gaps
- I did not fetch the LangGraph multi-agent docs (supervisor/swarm) or the LangChain model-integration list, so multi-agent claims for LangGraph rest only on the README.
- Make AI Agents' supported model providers and memory are not stated on its AI Agents page.
- The n8n AI Agent node's memory sub-nodes and supported model list were not fetched.

## Q3. Human-in-the-loop: approval steps and interrupts, and whether approval is bound to the exact payload

### Takeaway
All five offer pause-and-approve mechanisms. Where documented, the reviewer sees the tool name and parameters (n8n, LangChain middleware) or the task output (CrewAI webhooks). Some let the reviewer edit the arguments before execution (LangChain "edit", the LangGraph resume payload, Zapier "edit the Zap's output"). None of the fetched documentation describes binding an approval to a hash of the exact payload. The approval is tied to a paused run or thread (thread_id, execution_id/task_id, or a Zap run), not to an integrity digest of the action content.

### Cited Findings
**Zapier**
- A "Request approval" step adds a checkpoint inside a Zap. Reviewers are notified by email or Slack, or through a second Zap. On rejection the Zap either stops or continues along a defined path. — [Zapier blog: Human in the loop](https://zapier.com/blog/human-in-the-loop/) (published November 2025, updated October 2026)
- Reviewers can be allowed to "edit the Zap's output" before approving. Approvals and rejections are recorded in the account audit log. "Collect Data" gathers structured input from a reviewer. — [Zapier blog: Human in the loop](https://zapier.com/blog/human-in-the-loop/)
- An AI by Zapier step has a "Require approval before running" option, off by default. — [Zapier blog: Human in the loop](https://zapier.com/blog/human-in-the-loop/)
- After the Agents consolidation, approval is set per tool rather than per agent. The AI step also pauses for a human if one run exceeds 75 tasks, and the post says this limit will become adjustable later. — [Zapier blog: Agents is now AI by Zapier](https://zapier.com/blog/zapier-agents-is-now-ai-by-zapier/)
- A separate feature, "Require approvals for changes to Zaps", is Enterprise-only and in beta. It governs edits to Zaps, not runtime actions. — [Zapier pricing](https://zapier.com/pricing)

**Make**
- The AI Agents FAQ says "You can set clear rules, add manual approvals, or stop the Agent at specific points." — [Make AI Agents](https://www.make.com/en/ai-agents)

**n8n**
- When an AI Agent calls a tool with human review enabled, the workflow pauses. "If approved, the tool executes with the AI-specified input. If denied, the action is canceled and the AI is informed of the rejection." — [n8n docs: HITL for tools](https://docs.n8n.io/advanced-ai/human-in-the-loop-tools/)
- The reviewer gets a request "showing which tool the AI wants to use and with what parameters". The `$tool.name` and `$tool.parameters` variables can be placed in the review message. — [n8n docs: HITL for tools](https://docs.n8n.io/advanced-ai/human-in-the-loop-tools/)
- Review channels are n8n Chat, Slack, Discord, Telegram, Microsoft Teams, Gmail, WhatsApp Business Cloud, Google Chat and Outlook. The review channel can differ from the chat channel. The page does not say whether reviewers can edit parameters or which version introduced the feature. — [n8n docs: HITL for tools](https://docs.n8n.io/advanced-ai/human-in-the-loop-tools/)

**CrewAI**
- `human_input=True` on a task makes the agent prompt the user "before delivering its final answer". — [CrewAI docs: Human input on execution](https://docs.crewai.com/en/learn/human-input-on-execution)
- In AMP, webhook-based HITL works like this. The crew pauses in "Pending Human Input". A webhook delivers the Execution ID, Task ID and task output. The human calls `{BASE_URL}/resume` with `execution_id`, `task_id`, `human_feedback` and `is_approve`. Negative feedback retries the task with the feedback as added context. Webhook URLs must be passed again, because "Webhook configurations are NOT automatically carried over from kickoff". — [CrewAI AMP docs: Human-in-the-loop](https://docs-platform.crewai.com/platform/en/guides/human-in-the-loop)
- `@human_feedback` in Flows requires CrewAI 1.8.0 or later. It is email-first, so responders can reply to the email without logging in, and it can also be handled in the Enterprise dashboard. Routing uses rules, and "If no routing rule matches, the deployment creator is notified". Auto-response supplies a fallback when no one replies within the timeout. — [CrewAI AMP docs: Human-in-the-loop](https://docs-platform.crewai.com/platform/en/guides/human-in-the-loop)

**LangGraph / LangChain**
- `interrupt()` pauses the graph, saves state, and "waits indefinitely until you resume execution". You resume with `Command(resume=...)` on the same `thread_id`, and the resume value becomes the return value of `interrupt()`. This requires a checkpointer. — [LangGraph docs: Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)
- An interrupt can sit inside a tool, for example `send_email`. The resume payload can approve the call, override its arguments, or cancel it. — [LangGraph docs: Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)
- Caveats: on resume the node "restarts from the beginning", so code before `interrupt()` runs again and side effects should be idempotent. Resume values are matched by index. A bare try/except around `interrupt()` must be avoided. — [LangGraph docs: Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)
- LangChain `HumanInTheLoopMiddleware` takes per-tool `interrupt_on` settings: `True`, `False` (auto-approve), or `InterruptOnConfig` with `allowed_decisions`, `description` and a `when` predicate on the arguments. The decisions are approve, edit (modified args), reject (with feedback), and respond. The docs warn: "Do not use `respond` to deny side-effecting tools…". — [LangChain docs: Human-in-the-loop](https://docs.langchain.com/oss/python/langchain/human-in-the-loop)
- The interrupt identifies the call by its `tool_call_id`, `name` and `args`. Decisions are returned as an ordered `decisions` list (batched, the default) or a dict keyed by interrupt ID (per-call mode, recommended for new agents). — [LangChain docs: Human-in-the-loop](https://docs.langchain.com/oss/python/langchain/human-in-the-loop)

### Inferences
- LangChain/LangGraph and Zapier allow the approver to change arguments or output. That means "the payload that was approved" and "the payload that the model proposed" can legitimately differ. Run or thread binding, as opposed to content-hash binding, is the documented model in all five.
- Because LangGraph re-executes the node on resume, a system that binds approval to a payload hash would need the payload to be deterministic on re-execution. This is an inference from the documented re-execution behaviour.

### Gaps
- None of the pages fetched mention cryptographic or hash binding of approvals to payloads. I found no source confirming or denying such a feature in any of the five.
- Whether n8n reviewers can edit tool parameters, and the n8n version that introduced HITL for tools, were not stated.
- Make's approval mechanics (which module, channels, timeouts) are documented only at FAQ level.
- Timeouts for Zapier approval steps were not stated in the article.

## Q4. Self-hosting and multi-tenancy options

### Takeaway
Zapier and Make are cloud-only in the sources fetched. n8n can be self-hosted (Community, Business, Enterprise) and has "projects" for internal separation. CrewAI AMP can be deployed on CrewAI cloud, in your own VPC, or on your own infrastructure. LangSmith offers Cloud (US/EU), Hybrid and fully Self-Hosted, with the latter two Enterprise-only. None of the sources describes product-level multi-tenancy for building a SaaS on top. Separation is by workspace, project or team within an account.

### Cited Findings
- **Zapier:** The pricing page mentions no self-hosting or data residency option. Enterprise adds SCIM, custom data retention, BYOM via AWS Bedrock, and 1-year version history. SAML SSO is on Team and Enterprise. — [Zapier pricing](https://zapier.com/pricing)
- **Make:** The pricing page text fetched mentions no on-prem option or SSO. Enterprise lists enterprise apps such as Workday and ServiceNow. Usage limits per 10,000 credits per month are 5 GB data transfer, 10 MB data storage, and 667 webhook queue slots (maximum 10,000). — [Make pricing](https://www.make.com/en/pricing)
- **n8n, by plan:**
  - Starter (Cloud): 1 shared project.
  - Pro (Cloud): 3 shared projects and admin roles.
  - Business (self-hosted only): 6 shared projects, SSO/LDAP, queue mode, Git version control.
  - Enterprise (cloud or self-hosted): unlimited shared projects, external secret store, log streaming, environments (dev and prod), 200+ concurrency.
  - Community Edition: self-hosted from GitHub.

  — [n8n pricing](https://n8n.io/pricing/)
- **n8n:** The Sustainable Use License limits use to "your own internal business purposes". — [n8n LICENSE.md](https://raw.githubusercontent.com/n8n-io/n8n/master/LICENSE.md)
- **CrewAI:** AMP can be deployed "on CrewAI cloud, your own VPC, or your own infrastructure". Enterprise includes Dedicated VPC and NAT. — [CrewAI pricing](https://www.crewai.com/pricing). The README says: "Deploy CrewAI AMP on-premise or in the cloud…". — [crewAIInc/crewAI GitHub](https://github.com/crewAIInc/crewAI)
- **LangSmith / Agent Server:**
  - Cloud is fully managed and hosted in the US or EU.
  - Hybrid (SaaS control plane with a self-hosted data plane) is Enterprise-only.
  - Self-Hosted (in your VPC) is Enterprise-only.
  - Enterprise includes custom seats and workspaces and custom SSO.
  - Serverless Agent Servers scale to zero when idle, and dedicated servers are always on.

  — [LangChain pricing](https://www.langchain.com/pricing)
- **CrewAI and LangGraph as libraries:** both are MIT-licensed, so they can be embedded and self-hosted in any application, including a multi-tenant one. Tenant isolation is then the host application's responsibility. — [CrewAI GitHub](https://github.com/crewAIInc/crewAI); [LangGraph GitHub](https://github.com/langchain-ai/langgraph) (licence fact cited; the isolation point is an inference)

### Inferences
- For a multi-tenant product such as NEXUS AI, the documented options split two ways. One is to embed MIT libraries (CrewAI, LangGraph) and implement tenancy yourself, for example with PostgreSQL row-level security. The other is to consume a platform whose separation unit is a workspace or project in the vendor's account model (Zapier teams, n8n projects, LangSmith workspaces).

### Gaps
- No vendor page fetched documents row-level or tenant-level data isolation for end customers of a product built on it.
- n8n's embed licence terms are not covered.
- Make's enterprise on-prem agent was not documented in the content fetched.

## Q5. Current public pricing (USD)

### Takeaway
Zapier and LangSmith publish USD prices. Zapier bills by tasks and LangSmith by seats, traces and LSUs. n8n's pricing page showed prices only in EUR when fetched. Make's and CrewAI's official pages, as fetched, showed no prices: Make's figures below come from third parties and conflict, and CrewAI's paid tier is "Custom".

### Cited Findings
**Zapier** (all prices are per month; "annual" means the monthly rate when billed yearly) — [Zapier pricing](https://zapier.com/pricing)
- Free: $0 per month for 100 tasks per month, two-step Zaps only.
- Pro starts at $19.99 per month billed annually ($29.99 monthly) for 750 tasks per month. Other points:
  - 2,000 tasks: $49 annual / $73.50 monthly
  - 10,000 tasks: $129 / $193.50
  - 100,000 tasks: $489 / $733.50
  - 2,000,000 tasks: $3,389 / $5,099
- Team starts at 2,000 tasks for $69 annual / $103.50 monthly. Other points:
  - 10,000 tasks: $169 / $253.50
  - 100,000 tasks: $599 / $898.50
  - 2,000,000 tasks: $3,999 / $5,999
- Enterprise is custom, with an annual task limit.
- Pay-per-task overage is 2.5x the base rate on monthly plans and 1.25x on annual plans. Usage pauses at 3x the subscription.
- AI by Zapier steps are priced by model tier and per tool call; the rates are on zapier.com/pricing/rates, which was not fetched. The page also says: "All plans include basic access, with premium add-ons available for purchase."
- AI steps bill as tasks. Default models are free, and other tiers carry multipliers of 1, 3 or 5 tasks. This replaces the old "activities" billing for Agents. — [Zapier blog](https://zapier.com/blog/zapier-agents-is-now-ai-by-zapier/)
- Older standalone Agents pricing (Pro at $50 per month for 1,500 activities; a free plan with 400 activities) appears only on third-party listings and is superseded by task billing. — [Capterra](https://www.capterra.com/p/10042120/Zapier-Agents/); [Zapier blog](https://zapier.com/blog/zapier-agents-is-now-ai-by-zapier/)

**Make**
- The official page, as fetched, showed Free at 1,000 credits per month and the tiers Core, Pro, Teams and Enterprise. **USD prices were not present in the fetched content**, likely because they render client-side. It says annual payment is cheaper and that AI Provider features "may consume more credits". — [Make pricing](https://www.make.com/en/pricing)
- Third-party figures, which are unverified and conflict with each other:
  - Zapier's blog and Lindy list Core at $12, Pro at $21 and Teams at $38 per month, billed annually, for 10,000 credits.
  - Emergent lists the monthly rates as $16, $28 and $51.
  - G2 (updated 2026-04-22) lists $9, $16 and $29.

  — [Zapier blog: Make pricing](https://zapier.com/blog/make-com-pricing/); [Lindy](https://www.lindy.ai/blog/make-com-pricing); [Emergent](https://emergent.sh/learn/make-pricing); [G2](https://www.g2.com/products/make-formerly-integromat/pricing)

**n8n** (the page showed **EUR only**; no USD figures were present) — [n8n pricing](https://n8n.io/pricing/)
- Starter (Cloud): €20 per month billed annually, 2.5K executions per month, unlimited active workflows, concurrency 5.
- Pro (Cloud): €50 per month billed annually, 10K executions per month, concurrency 20 or 50 (the plan card and the table disagree).
- Business (self-hosted): €667 per month billed annually, 40K executions per month.
- Enterprise: contact sales.
- Community Edition: free, self-hosted.
- The page did not show monthly-billing prices.

**CrewAI** — [CrewAI pricing](https://www.crewai.com/pricing)
- Basic: Free, with 50 workflow executions per month.
- Enterprise: "Custom" price. Executions are offered, but no counts are given.
- No USD amounts are shown.

**LangSmith (LangChain)** — [LangChain pricing](https://www.langchain.com/pricing)
- Developer: $0 per seat per month, 1 seat, 5k base traces per month, then pay as you go.
- Plus: $39 per seat per month, 10k base traces per month. It includes 1 small serverless Agent Server and 37 Fleet LSUs per month.
- Enterprise: custom, billed annually upfront.
- One LSU (LangChain Standard Unit) costs $1.00.
- Agent Server is metered per resource:
  - runtime compute: 0.0675 LSU per vCPU-hour
  - runtime memory: 0.0090 LSU per GiB-hour
  - database compute: 0.177 LSU per vCPU-hour
  - database memory: 0.025 LSU per GiB-hour
- "Uptime is the duration your Agent Server's database is live and persisting state."
- No per-node-executed price is shown; that was the older LangGraph Platform model, which the current page does not show.
- The per-trace overage rate is not shown.
- Startups can get credits of up to $10,000.

### Inferences
- The billing units differ across the five: tasks (Zapier), credits (Make), executions (n8n, CrewAI), and seats plus traces plus LSU resource metering (LangSmith). A comparison table needs a "billing unit" column rather than a single price column.

### Gaps
- Make's official USD prices could not be read from make.com on 2026-12-08, so the third-party figures above are unverified.
- n8n's USD prices were not displayed. Only EUR was visible to the fetcher, possibly due to geo or currency detection.
- CrewAI Enterprise pricing is not public.
- Zapier per-model AI rates (zapier.com/pricing/rates) and the price of premium Agents add-ons were not fetched or not shown.
- The LangSmith per-trace overage price is not shown on the page.
