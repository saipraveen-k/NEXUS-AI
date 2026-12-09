# The NEXUS AI Vision

This chapter states the product vision in the project's own terms, then tests each element against the implementation. Where the vision reaches beyond the code, the gap is named. The aim is to give investors, business readers and engineers one shared, honest picture of what "autonomous business operating system" means here.

## An autonomous business operating system

An operating system, in the ordinary sense, does three things: it manages shared resources, it schedules work, and it enforces permissions between the programs that use those resources. The NEXUS AI vision borrows that analogy for a business:

- **Shared resources** are the business's records — customers, deals, money, content, documents — held in one database rather than in separate tools.
- **Scheduled work** is agent tasks and workflows, run by a durable background worker that survives restarts and never runs the same task twice at once.
- **Permissions** are the roles of people (owner, admin, member, viewer), the tool allowlists of agents, the three action levels, and the approval gateway.

> **Analysis.** The analogy holds well for the second and third points and partly for the first. The worker (`apps/api/app/worker.py`) and the policy engine (`apps/api/app/tools/policy.py`) are genuinely OS-like: one claims work with `FOR UPDATE SKIP LOCKED` and leases, the other mediates every tool call. The shared record exists for CRM, finance, marketing and knowledge, but integrations with external systems are imports (HubSpot, QuickBooks) rather than two-way synchronisation, so the platform does not yet replace those systems of record. "Autonomous" is qualified throughout: agents read and reason autonomously; they act only with approval unless an organization explicitly allows internal (Level 1) changes.

## A virtual AI workforce

The vision describes a team of specialist AI colleagues — a researcher, a salesperson, a marketer, a finance analyst, an operations manager, an executive assistant — coordinated by a supervisor. In the implementation each of these is an **agent template**: a named configuration of instructions, model, effort level, tool allowlist and limits (`apps/api/app/agents/templates.py`). Organizations add the agents they want and can change any of them; every change creates a new immutable version.

Table: The workforce metaphor mapped to the implementation

| Metaphor | Implementation | Evidence |
| --- | --- | --- |
| A colleague with a role | An agent with a type and instructions | `agents`, `agent_versions` tables |
| What the colleague may look at | Level 0 tools on the agent's allowlist | `tools/builtin.py` `TOOLS`; `tools/policy.py` |
| What the colleague may change | Level 1 and Level 2 tools, gated by approval | `services/approvals.py` |
| A manager assigning work | The Supervisor's `delegate_to_agent` tool | `runtime/engine.py` `_delegate` |
| A working day's limits | `max_steps`, `token_budget`, `timeout_seconds`, `max_output_tokens` | `schemas/agents.py` `AgentLimits` |
| A personnel file | Version history and run records | `agent_versions`, `agent_runs`, `run_events` |

The metaphor is useful but should not be over-read. The agents do not remember earlier work beyond the last ten successful turns of the same conversation (`HISTORY_TURNS = 10` in `apps/api/app/runtime/executor.py`), they do not act on their own initiative (a person, a schedule or a trigger starts every task), and only the Supervisor can hand work to another agent.

## Unified business intelligence

The vision promises one view of the business. The implementation offers it in two forms:

1. **Deterministic module overviews** — sales pipeline, customer health, finance summary, marketing performance, operations health and an executive cross-module overview — each computed by SQL in a service (`services/crm.py`, `services/finance.py`, `services/marketing.py`, `services/operations.py`, `services/executive.py`) and shown on its Intelligence page.
2. **Agent answers grounded in those overviews** — the same figures exposed as Level 0 tools (`finance.summary`, `crm.pipeline_summary`, `executive.overview` and others), so an agent's answer starts from the numbers the pages show.

This order matters: the numbers exist without the AI, and the AI is asked to explain them, not to compute them.

## Human-in-the-loop autonomy

The project's autonomy model is the single most important part of the vision. It is stated in the platform preamble that opens every agent's system prompt (`apps/api/app/ai/prompts.py`): untrusted content is data, figures are never invented, facts are separated from analysis, **external actions are never performed directly**, and answers are concise. The prompt is a request; the enforcement is in code:

- The policy engine decides, per tool call, whether to allow, deny or require approval. The model cannot change the decision.
- Approval is bound to the exact payload by a SHA-256 hash, and the database refuses edits to the stored payload.
- The approved action runs once, as the approving person, with the approval's id as the idempotency key.

> **External evidence.** Human-oversight guidance converges on this shape. OpenAI's *Practices for Governing Agentic AI Systems* recommends constraining the action space and requiring approval for consequential actions [E70]. The Model Context Protocol specification says there "SHOULD always be a human in the loop with the ability to deny tool invocations" [E76]. Article 14 of the EU AI Act requires that high-risk systems can be "effectively overseen by natural persons" [E105]. Mitchell et al. argue that fully autonomous agents should not be developed at all [E72].

## Multi-agent architecture and cross-department coordination

The vision imagines departments collaborating through their agents: the Sales Agent asks the Finance Agent whether a prospect has paid its last invoice; the Executive Agent summarises all departments. The implementation supports one pattern for this — **Supervisor-led delegation**, one level deep — and a second, simpler pattern — **workflows**, in which up to ten agent steps run in sequence, each receiving the previous step's output as fenced data.

[[fig:new-agent-ecosystem]] in Chapter 7 shows the full ecosystem: the Supervisor's two workspace tools and its single delegate tool, and the nine specialist templates it can call. Specialists cannot delegate further, which bounds the cost and the blast radius of a single request.

## Multi-industry applicability

A business operating system must fit businesses that differ. NEXUS AI handles variation in three ways: editable agent instructions per organization, organization-level instructions in the system prompt, and **industry packs** that install a set of agents with an industry focus and a pair of starter workflows (`apps/api/app/agents/industry.py`). Four packs exist: professional services, e-commerce, software (SaaS) and real estate. Pack workflows are installed with manual triggers, so nothing runs until someone starts it. Chapter 30 analyses eleven industries, separating what the current packs support from what would need new tools or integrations.

## Comparing three ways of working

![Three operating models compared: separate tools with people carrying context; a separate AI assistant with copy-and-paste; and NEXUS AI, where agents use shared records through permissioned tools and an approval gateway. Source: authors' analysis.](../diagrams/svg/new-traditional-vs-nexus.svg "Traditional software, AI-assisted work and NEXUS AI")

Table: Traditional, AI-assisted and NEXUS AI operations compared (analysis)

| Dimension | Traditional software | AI-assisted (separate chatbot) | NEXUS AI (as implemented) |
| --- | --- | --- | --- |
| Where records live | Several tools | Several tools; pasted into chat | One tenant-isolated database for CRM, finance, marketing, knowledge |
| Who reads and summarises | People | The chatbot, from pasted text | Agents, through read-only tools over live records |
| Who acts | People | People, after copying the answer | People approve; the platform executes the approved payload once |
| Numbers | Reports from each tool | Generated by the model | Computed by SQL; briefings checked against a fact sheet |
| Audit trail | Per tool, if any | None | Run events, tool calls, approvals and an append-only audit log |
| Permissions | Per tool | The chatbot's own account | Roles, tool allowlists, action levels, row-level security |
| Setup effort | Per tool | Low | Templates, industry packs; integrations need OAuth apps |

## Long-term product vision

The long-term vision, as reconstructed from `docs/architecture/roadmap.md` and the product brief, has four strands:

1. **A system of record, not only a system of insight** — two-way sync with accounting and CRM tools, bank feeds and publishing integrations. *Status: planned.*
2. **Organizational memory** — agents that learn the business over time from documents, interactions and outcomes, with semantic search. *Status: pgvector installed; no embeddings; planned.*
3. **Enterprise governance** — SSO, KMS-backed keys, finer-grained roles, policy per agent and per tool. *Status: planned.*
4. **A marketplace of industry packs and agents** distributed through networks such as BNI. *Status: four packs exist; the distribution model is a proposal (Chapter 37).*

> **Analysis.** The vision is coherent, and the implementation has built its hardest and least glamorous parts first: tenancy, governance, deterministic numbers, a durable runtime and tests. The parts still missing — deployment, billing, semantic memory, two-way sync — are well understood engineering, not research. The largest open question is not technical but commercial: whether small businesses will adopt an approval-first agent platform, and through which channel. Chapters 36–38 examine that question with explicitly hypothetical numbers.
