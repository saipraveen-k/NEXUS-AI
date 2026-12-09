# Appendix J — Glossary

This glossary defines the terms as they are used in this book and in the NEXUS AI code. Where a term has a wider meaning elsewhere, the NEXUS AI meaning is given first.

Table: Glossary of terms

| Term | Meaning |
| --- | --- |
| Action level | The risk class of a tool. **Level 0** (read) runs automatically. **Level 1** (internal write) needs approval unless the organization enables automatic Level 1 actions. **Level 2** (external action) always needs approval. Defined in `apps/api/app/tools/policy.py` (Chapter 11). |
| Agent | A configuration of the shared agent runtime: instructions, model, effort level, tool allowlist and limits. It is not a separate program (Chapter 7). |
| Agent run | One execution of an agent for a task, recorded in `agent_runs`. A Supervisor delegation creates a child run. |
| Agent Studio | The page where agents are created, edited, versioned and test-run. |
| Agent template | One of the ten predefined agent configurations in `apps/api/app/agents/templates.py`. |
| Agent version | An immutable snapshot of an agent's configuration. Every save creates a new one, and each run records the version it used. |
| Alembic | The database migration tool used by the API. There are 20 migrations (`0001`–`0020`). |
| Allowlist | The list of tools an agent may call. A tool missing from the list is denied, whatever its level. |
| Append-only | A table whose rows cannot be changed after insertion: for example `audit_logs`, `interactions` and ledger transactions (Chapters 14, 17, 21). |
| Approval | A held Level 1 or Level 2 action, stored with its exact payload, a SHA-256 hash and an expiry. Only an admin or owner can approve it, and it executes once (Chapter 11). |
| Approval gateway | The service (`apps/api/app/services/approvals.py`) that creates, approves, rejects, expires and executes approvals. |
| Argon2id | The memory-hard password hashing algorithm used for user passwords. |
| Audit log | The append-only record of security-relevant actions (`audit_logs`). Admins can export it, and the export is itself audited. |
| BNI | Business Network International, a referral-networking organization. In this book the term stands for referral networks generally (Chapter 29). |
| Command Center | The page where tasks are submitted and their run timelines followed live (Chapter 13). |
| Condition (workflow) | A rule deciding whether a workflow step runs: `always`, `previous_contains` or `previous_not_contains`. The test is a case-insensitive substring match (D-12). |
| CRM | Customer relationship management: contacts, deals, interactions, follow-ups and referrals (Chapter 14). |
| Delegation | The Supervisor's ability to start a child run of another active agent, one level deep (Chapter 8). |
| Draft | An internal draft (email, social post, note or report) saved for people to review with `drafts.create`. Nothing is sent. |
| Effort | The reasoning-effort setting passed to the model (low to max, depending on the model). |
| Event trigger | A workflow trigger started by a POST to a secret webhook URL. Only a hash of the token is stored. |
| Executive report | A briefing produced by `POST /executive/reports`. It is a stored snapshot of exact figures with a `facts_hash`, plus the Executive Agent's text, checked for unverified numbers (Chapter 20). |
| Facts hash | The SHA-256 hash of an executive report's fact sheet. It proves which figures the briefing was based on. |
| Figures check | The deterministic check (`unverified_numbers`) that lists numbers in a briefing that do not appear in the fact sheet. |
| FORCE ROW LEVEL SECURITY | A PostgreSQL option that applies RLS even to the table owner. It is not enabled in development (R-3). |
| Human in the loop | A design in which a person must approve before an automated action takes effect. |
| HMAC | A keyed hash used to sign outbound webhooks, so that the receiver can verify the sender. |
| Idempotency key | A value that lets a receiver recognize a repeated request. NEXUS AI derives it from the approval id. |
| Inbound trigger | A workflow trigger that polls a connected Gmail, Outlook or Slack account for new messages. |
| Industry pack | A predefined set of agents with an industry focus and manual workflows for one sector (Chapter 30). |
| Knowledge base | The organization's uploaded documents, split into sections and searched by full-text search with citations (Chapter 16). |
| Lease | The time for which a worker owns a claimed task. If the lease expires, another worker can reclaim the task. |
| Level 0, 1, 2 | See *action level*. |
| LLM | Large language model, such as Claude or Gemini. |
| Membership | The link between a user and an organization, with a role: owner, admin, member or viewer. |
| MCP | Model Context Protocol, an open protocol for exposing tools and data to models. It is not implemented in NEXUS AI and is proposed in Chapter 41. |
| Minor units | Integer amounts in the smallest unit of a currency (for example cents). All money in NEXUS AI is stored this way. |
| MultiFernet | The symmetric encryption used for stored credentials. It supports key rotation. |
| Organization | A tenant: a business workspace whose data is isolated from every other organization. |
| PKCE | Proof Key for Code Exchange, an OAuth extension that protects the authorization code (RFC 7636). |
| Payload binding | Tying an approval to a hash of the exact action payload, so that the approved content is exactly what executes. |
| pgvector | A PostgreSQL extension for vector similarity. It is installed but unused, and planned for semantic search. |
| Plan | A usage tier (Free, Team or Business) that sets limits on members, agents, workflows, documents and monthly tokens. |
| Policy engine | `evaluate_tool_call`: the function that decides whether a requested tool call is allowed, denied or held for approval. |
| Prompt injection | Text in data, such as a web page, email or document, that tries to make a model follow instructions it should not follow. *Indirect* injection arrives through retrieved content [E97]. |
| Provider router | The component that sends each model call to Anthropic or Google, according to the agent's model (Chapter 9). |
| RLS | Row-level security: PostgreSQL policies that filter rows by the current organization and user. |
| Run event | A step in a run's timeline (`run_events`), such as `model.turn`, `tool.call` or `approval.required`. |
| Server tool | A tool executed by the model provider (`web.search`, `web.fetch`, Claude only), rather than by NEXUS AI. |
| SKIP LOCKED | A PostgreSQL locking option that lets several workers claim different rows without waiting for each other. |
| SSRF | Server-side request forgery: making a server call internal addresses. Webhook targets are checked against private ranges. |
| Supervisor | The agent template that can delegate to other agents. |
| System session | A database session used for cross-tenant background work, such as scheduling and authentication. It runs as the connecting role, which owns the tables and so is not filtered by RLS (Chapter 22). |
| Task | A request for an agent to do something, recorded in `tasks` and executed by the worker. |
| Tenant session | A database session with `SET LOCAL ROLE nexus_app` and the organization and user settings, so that RLS applies. |
| Token (model) | The unit in which model input and output are counted and billed. |
| Token budget | The maximum number of model tokens a single run may use (200,000 by default). |
| Tool | A function an agent can call, with a name, an input schema, a level and a handler (Appendix F). |
| TOTP | Time-based one-time password, the second factor in two-factor sign-in (RFC 6238). |
| Trigger | What starts a workflow run: manual, schedule, event, inbox or Slack. |
| Untrusted content | Tool output, documents, emails and web pages that the model is told to treat as data, not instructions. They are fenced and labelled in the prompt. |
| Worker | The background process that claims and runs tasks, workflow runs, schedules and inbound polls (`apps/api/app/worker.py`). |
| Workflow | An ordered list of up to ten agent steps, with conditions and a trigger (Chapter 12). |
| Workflow run | One execution of a workflow, with per-step state and the trigger payload (`workflow_runs`). |
