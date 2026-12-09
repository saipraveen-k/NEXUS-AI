# Case Studies

This chapter follows NEXUS AI through eight business scenarios from start to finish. Each one is reconstructed from the code, the tests and, where they exist, the live runs recorded on 2026-12-08. They are not customer stories: NEXUS AI has no customers. Every study opens with an **evidence label**:

- **Recorded** means the steps were observed in this environment.
- **Tested** means automated tests with scripted model providers or mocked provider HTTP cover the steps, but they have not been run live.
- **Hypothetical** means the scenario is put together from implemented parts, but the whole has never been executed.

Every study answers the same eleven questions: the initial request, events, agents, tools, data movement, API calls, database changes, permissions, approval, output and failure handling.

All the studies share some common mechanics. A task submitted through `POST /api/v1/tasks` creates a `tasks` row and an `audit_logs` entry `task.created`. A worker claims the task with `FOR UPDATE SKIP LOCKED` and creates an `agent_runs` row. It then writes `run_events` for each step: `run.started`, `model.turn`, `tool.call`, `tool.denied`, `tool.failed`, `approval.required`, `delegation.started` and `delegation.finished`, and finally `run.finished` or `run.failed`. Each client tool call also writes a `tool_calls` row, and each model turn writes a `usage_records` row. Each step of a workflow is an ordinary task, so the same rules apply inside workflows.

## Case study 1 — From a customer research request to a recorded follow-up

**Evidence label:** a mixture. The parts are labelled step by step below. Steps 1, 3, 4 and 5 match the live run recorded on 2026-12-08. That run was a workflow step (Chapter 12), not a Supervisor task. Delegation in step 2 is covered by tests only. Step 6 requires a connected Google account. Step 7 requires a separate Level 1 action. Step 8 is computed by implemented code that reads the records step 7 creates.

![Case study 1: an owner asks for a follow-up; the Supervisor delegates research and drafting; the Sales Agent's write becomes an approval; a person approves the exact payload, which executes once and is audited. Source: author, from `runtime/engine.py`, `services/approvals.py` and the live run of 2026-12-08.](../diagrams/svg/new-case-study-follow-up.svg "Case study: research to follow-up")

### Step 1 — The owner asks for customer research

The owner opens the Command Center and asks the Supervisor: "Research Grace Hopper's account and prepare a follow-up email." The web app sends `POST /api/v1/tasks` with the agent id and the prompt. The API checks three things before anything runs:

- The caller is a member or above.
- The organization's task rate limit (60 per hour) and monthly token limit are not exceeded.
- An AI provider is configured.

The API then inserts a `queued` task and returns it. The page polls `GET /api/v1/tasks/{id}/timeline?after_seq=…` every 1.5 seconds.

**Status.** Implemented and verified (task submission and the timeline are verified live).

### Step 2 — The Supervisor delegates research and sales analysis

The worker starts the Supervisor's run at depth 0. The Supervisor is the only agent offered `delegate_to_agent`. It delegates "account research for Grace Hopper" to the Research Agent, then "draft a follow-up" to the Sales Agent. Each delegation runs as a **child run**:

- The child run is linked to its parent and charged to the parent's token budget.
- It is recorded as `delegation.started` and `delegation.finished`.
- It cannot delegate again.

**Status.** Implemented but **tested only** (`test_supervisor_delegates_to_specialist`, scripted provider). No Supervisor exists in the demo organization, and delegation has not been observed live (Chapter 8, L-04).

### Step 3 — An agent prepares the CRM information

The Research Agent, or the Sales Agent directly, calls `crm.search_contacts` and `crm.get_contact`, which returns the contact with its interaction history, deals and referrals. It may also call `crm.pipeline_summary`. These are Level 0 tools, so the policy engine allows them at once. Each call is recorded as a `tool.call` event and a `tool_calls` row.

**Status.** Recorded. In the live run, the Sales Agent made three `crm.search_contacts` calls and one `crm.get_contact` call. The CRM figures it reported matched the database.

### Step 4 — The agent drafts a follow-up email

The Sales Agent can do this in one of two ways:

- **Save an internal draft** with `drafts.create`, a Level 1 action. The draft has a kind (`email`), a title and a body.
- **Prepare a real email** with `gmail.send` or `outlook.send_mail`, a Level 2 action. The email has a recipient, a subject and a body.

The Sales Agent template contains only `drafts.create`. An admin would have to add a send tool to the agent's allowlist and connect the account first.

**Status.** Recorded for `drafts.create`. In the live run, the draft became a pending approval because automatic Level 1 actions are off.

### Step 5 — A person reviews and approves

The policy engine returns *approval required*. The gateway then:

- stores the payload;
- stores SHA-256 of the tool name and payload;
- sets an expiry of 24 hours, the organization default;
- records an `approval.required` event.

The model receives a message saying that the action was submitted for approval and has **not** been carried out. The run finishes with the pending approval listed.

An admin opens the Approvals page, which shows the exact payload: the recipient, subject and body for an email. The admin then approves it with `POST /api/v1/approvals/{id}/approve` and the hash they reviewed. The gateway checks three hashes: the recomputed hash, the stored hash and the reviewed hash. It also checks that the approval has not expired. It then moves the status from `pending` to `executing` with a conditional `UPDATE`, so the action can run only once.

**Status.** Recorded up to the pending approval. The live approval was still pending on 2026-12-09. Approval execution is verified by tests and earlier live approvals (Chapter 11).

### Step 6 — The authorized integration executes

For `gmail.send`, the gateway executes the payload **as the approving admin**, through the organization's Google connection:

- The OAuth tokens are decrypted with MultiFernet.
- The Message-ID is derived from the approval id, so a retry is recognizable.
- The result is recorded with status `executed` and the audit entry `approval.executed`.

The original agent run is **not** resumed (T-02). The approved action is the end of that chain.

**Status.** Requires external credentials or configuration. The code is tested with mocked Google HTTP. No Google account has been connected in this environment.

### Step 7 — The interaction is recorded

Recording that the email was sent does not happen automatically. One of two things has to happen:

- The agent requests `crm.log_interaction` (Level 1, approval by default) in the same run, together with `crm.set_follow_up` for the next date.
- A person logs the interaction on the contact page.

Interactions are append-only: the update policy was dropped and `UPDATE` was revoked.

**Status.** Hypothetical as a sequence. Each tool is implemented and tested.

### Step 8 — Executive intelligence reflects the activity

`GET /api/v1/executive/overview` computes its figures from the records at the moment it is called:

- new contacts and customers;
- pipeline by stage and currency;
- deals won;
- referrals;
- overdue follow-ups, which feed the operations findings.

A new interaction, a changed follow-up date or a won deal therefore appears in the next overview with no extra step. An executive report (`POST /api/v1/executive/reports`) takes a snapshot of these figures with a `facts_hash` and asks the Executive Agent for a briefing.

**Status.** Implemented and verified for the overview. This specific chain of activity is hypothetical.

### Summary of case study 1

Table: Case study 1 — eleven attributes

| Attribute | Content |
| --- | --- |
| Initial request | Owner's prompt to the Supervisor in the Command Center |
| Events | `run.started`, `delegation.started` ×2, `model.turn`, `tool.call`, `approval.required`, `delegation.finished` ×2, `run.finished`; audit `task.created`, `approval.approved`, `approval.executed` |
| Agents | Supervisor → Research Agent, Sales Agent |
| Tools | `crm.search_contacts`, `crm.get_contact`, `crm.pipeline_summary` (L0); `drafts.create`, `crm.log_interaction`, `crm.set_follow_up` (L1); `gmail.send` (L2, if allowlisted) |
| Data movement | CRM rows → tool results → model provider (Claude or Gemini); approved payload → Google API |
| API calls | `POST /tasks`, `GET /tasks/{id}/timeline`, `GET /approvals`, `POST /approvals/{id}/approve`; worker → model provider; gateway → Gmail API |
| Database changes | `tasks`, `agent_runs` (parent and children), `run_events`, `tool_calls`, `usage_records`, `approvals`, `drafts` or `interactions`, `audit_logs` |
| Permissions | Member submits; tools limited to each agent's allowlist; only admin or owner approve; RLS scopes everything to the organization |
| Approval | Level 1 and Level 2 actions held; exact payload with hash; 24-hour expiry; single execution |
| Output | Answer with findings and a pending approval; after approval, a sent email or saved draft |
| Failure handling | A denied tool returns an error to the model; an expired approval cannot be approved; a provider error marks the approval `failed` and audits it; a run over its limits fails with a reason |

> **Analysis.** The study shows the product's central promise working in the parts that were observed: agents gather and prepare, and a person decides. It also shows where the observed record ends. The two parts that matter most for a real customer workflow are delegation and sending through a connected mailbox, and neither has been exercised outside tests.

## Case study 2 — Finance analysis

**Evidence label:** Tested. The Finance tools and API are tested. No live Finance Agent run exists.

**Scenario.** On the first working day of the month, the owner asks the Finance Agent: "How did we do last month against budget, and who owes us money?"

Table: Case study 2 — finance analysis

| Attribute | Content |
| --- | --- |
| Initial request | Task to the Finance Agent with a period in the prompt |
| Events | `run.started`, `model.turn`, `tool.call` ×3–4, `run.finished` |
| Agents | Finance Agent (four read-only tools) |
| Tools | `finance.summary` (income, expenses and net per currency; optionally converted with recorded exchange rates), `finance.budget_status`, `finance.receivables`, `finance.list_transactions` (up to 50) — all Level 0 |
| Data movement | Integer minor-unit amounts → formatted results → model; the model explains the figures and does not calculate them |
| API calls | `POST /tasks`; the same figures are available directly at `GET /finance/summary` and on the Finance page |
| Database changes | Run records only; nothing in the ledger changes |
| Permissions | Any member can submit; the agent has no write tools at all |
| Approval | None needed, because nothing is changed |
| Output | A narrative with exact figures, over-budget categories and overdue invoices |
| Failure handling | If a currency has no exchange rate, the converted summary returns null and lists the missing currencies rather than estimating; a period longer than five years is refused |

> **Analysis.** Finance is the most conservative module: the agent can only read. Ledger entries come from people, CSV import or QuickBooks import (Chapter 17). That fits the risk. A wrong sentence in a briefing can be corrected; a wrong ledger entry would mislead every later report.

## Case study 3 — Marketing campaign content

**Evidence label:** Tested (`test_marketing_agent_reads_and_drafts_with_approval` and the marketing API tests).

**Scenario.** A marketer asks the Marketing Agent for two LinkedIn posts for the spring campaign, based on last quarter's results and the product guide.

Table: Case study 3 — marketing campaign

| Attribute | Content |
| --- | --- |
| Initial request | Task to the Marketing Agent |
| Events | `tool.call` for the reads; `approval.required` for each draft unless Level 1 auto-run is on |
| Agents | Marketing Agent |
| Tools | `marketing.list_campaigns`, `marketing.campaign_performance`, `knowledge.search` (L0); `web.search` and `web.fetch` with Claude models only; `marketing.draft_content` (L1) |
| Data movement | Campaign results and knowledge passages (marked untrusted) → model → draft content |
| API calls | `POST /tasks`; then `POST /marketing/content/{id}/submit`, `…/review` (admin), `…/schedule`, `…/published`, `…/results` |
| Database changes | `marketing_content` row in state `draft` with `content_hash`; on approval `approved_hash = content_hash` (enforced by a check constraint); later `marketing_results` |
| Permissions | Member drafts and submits; only an admin reviews; rejection needs a note and returns the item to draft |
| Approval | Two gates: the Level 1 draft action, then the content review, which is bound to the content hash. Editing approved content sends it back to draft |
| Output | Approved posts on the content calendar. **A person publishes them**, because NEXUS AI has no posting integration (L-13), then records the publication and results |
| Failure handling | A hash mismatch blocks approval; a cancelled item stays in the record |

## Case study 4 — Knowledge retrieval

**Evidence label:** Tested for search and citations (16 search tests). No live Knowledge Agent run exists.

**Scenario.** A new employee asks the Knowledge Agent: "What is our refund policy for annual plans?"

Table: Case study 4 — knowledge retrieval

| Attribute | Content |
| --- | --- |
| Initial request | Task to the Knowledge Agent |
| Events | `tool.call` (`knowledge.search`), `run.finished` |
| Agents | Knowledge Agent (one tool) |
| Tools | `knowledge.search` (L0): full-text `websearch_to_tsquery` ranked by `ts_rank_cd`, with an any-word fallback; returns 6 passages of at most 1,500 characters, each cited as "title, section N" and fenced as untrusted |
| Data movement | Previously uploaded documents (PDF, DOCX, text, up to 2 MB, split into chunks of about 1,200 characters) → passages → model |
| API calls | `POST /tasks`; or directly `GET /knowledge/search?q=…` |
| Database changes | Run records only |
| Permissions | Any member; RLS restricts search to the organization's own documents |
| Approval | None |
| Output | An answer citing document titles and section numbers |
| Failure handling | No match leads to an answer that says nothing was found; paraphrased questions can miss passages because search is keyword-only (L-06); instructions inside documents are treated as data |

## Case study 5 — Customer follow-up queue

**Evidence label:** Tested (follow-up tools). The Customer Success Agent has not been run live.

**Scenario.** Each morning a team member asks the Customer Success Agent which customers are due a follow-up, and asks it to prepare short check-in messages.

Table: Case study 5 — customer follow-up

| Attribute | Content |
| --- | --- |
| Initial request | Task to the Customer Success Agent: "Who is due a follow-up this week?" |
| Events | `tool.call` ×n; one `approval.required` per draft |
| Agents | Customer Success Agent |
| Tools | `crm.follow_ups` (overdue, due today, next 7, 30 or 90 days), `crm.get_contact`, `knowledge.search` (L0); `drafts.create`, `crm.set_follow_up`, `crm.log_interaction` (L1) |
| Data movement | Contacts and their history → model → drafts |
| API calls | `POST /tasks`, `GET /approvals`, `POST /approvals/{id}/approve` |
| Database changes | `drafts` rows; new follow-up dates on `contacts`; appended `interactions` |
| Permissions | The agent has **no send tool**; a person sends the message |
| Approval | Each Level 1 write is held unless the organization enables automatic Level 1 actions |
| Output | A list of due customers with prepared drafts |
| Failure handling | Rejected drafts are recorded and nothing changes; duplicates are visible in the approval inbox |

## Case study 6 — Scheduled business briefing

**Evidence label:** Hypothetical configuration of implemented features. Schedule triggers, conditions and each tool are implemented and tested, but this workflow has not been run.

![Case study 6: a weekly schedule runs the Executive Agent; if its output contains "RISK", the Operations Agent investigates failures and the Sales Agent prepares a draft for approval. Source: author's illustrative configuration from `runtime/workflows.py`.](../diagrams/svg/new-scheduled-briefing.svg "Scheduled business briefing")

Table: Case study 6 — scheduled briefing

| Attribute | Content |
| --- | --- |
| Initial request | An admin creates a workflow with trigger `schedule` (every 7 days; allowed range 15 minutes to 7 days) and three steps |
| Events | `workflow.run_started` audit; each step is an ordinary task with its own run events |
| Agents | Executive Agent → Operations Agent → Sales Agent |
| Tools | `executive.overview` (L0); `operations.recent_failures` (L0); `drafts.create` (L1) |
| Data movement | Previous step output (at most 6,000 characters) is passed to the next step as fenced data |
| API calls | `POST /workflows` (admin); the worker starts runs when they are due; `GET /workflow-runs/{id}` |
| Database changes | `workflow_runs` with per-step state; one task per step; a `drafts` row or approval |
| Permissions | Admin creates the workflow; runs execute as the workflow's creator |
| Approval | The Level 1 draft is held as in the other studies |
| Output | A weekly briefing in the run history; a held draft when risks appear |
| Failure handling | Schedules do not overlap; a failed step fails the run; the `RISK` condition is a substring test and can match "no risk" (D-12) |

> **Analysis.** This is an ordinary task with briefing instructions, **not** an executive report. The deterministic figures check (`unverified_numbers`) applies only to `POST /executive/reports`, so a scheduled briefing has no figures check. That is why Chapter 20 classifies scheduled briefings as partially implemented.

## Case study 7 — BNI referral opportunity

**Evidence label:** Tested (referral API and `crm.referral_summary`). The scenario is hypothetical.

The flow of a referral through NEXUS AI is shown in [[fig:new-bni-referral-flow]] (Chapter 29).

Table: Case study 7 — referral opportunity

| Attribute | Content |
| --- | --- |
| Initial request | A member records a referral from a chapter partner: `POST /crm/referrals`, with the partner contact, the referred contact and its status |
| Events | API audit entries; later an agent task |
| Agents | Sales Agent (or Executive Agent for a summary) |
| Tools | `crm.referral_summary` (counts, conversions and closed business by partner), `crm.get_contact` (L0); `drafts.create` (L1) for a thank-you note |
| Data movement | Referral rows → summary → model |
| API calls | `POST /crm/referrals`, `PATCH /crm/referrals/{id}` as the referral progresses, `GET /crm/referrals/summary` |
| Database changes | `referrals`; a `deals` row when the referral becomes an opportunity; `drafts` |
| Permissions | Member records referrals; only an admin deletes them |
| Approval | For the draft only |
| Output | Partner-level referral performance and a prepared thank-you |
| Failure handling | The referral status is a database enum, so undefined states are rejected; contacts from another organization are invisible under RLS |

## Case study 8 — Incoming email-triggered automation

**Evidence label:** Tested with mocked provider HTTP. It requires a connected Google or Microsoft account (external credentials).

![Case study 8: the worker polls the connected mailbox every 120 seconds, stores each new message as an untrusted trigger payload and starts a workflow whose agent drafts a reply for approval. Source: author, from `runtime/inbound.py`.](../diagrams/svg/new-inbound-email-automation.svg "Inbound email automation")

Table: Case study 8 — inbound email

| Attribute | Content |
| --- | --- |
| Initial request | An admin creates a workflow with trigger `inbox` for the connected Gmail or Outlook account |
| Events | The worker poll (default every 120 seconds, configurable 30–3,600) starts a run per new message, at most 5 per poll and 5 concurrent; then the usual run events |
| Agents | Customer Success Agent (for example) |
| Tools | `crm.search_contacts`, `knowledge.search` (L0); `drafts.create` (L1) |
| Data movement | Provider message (up to 20 fetched; text truncated to 2,000 characters) → `trigger_payload` → step 1 prompt, fenced as untrusted data |
| API calls | Worker → Gmail or Graph API; the cursor is stored to avoid duplicates |
| Database changes | `workflow_runs`, `tasks`, run records, `drafts` or approvals |
| Permissions | Provider calls run in a tenant session as the workflow's creator, who must still be a member; the agent can only use its allowlisted tools |
| Approval | The reply is a held draft. Sending would need a Level 2 tool and approval of the exact message |
| Output | A prepared reply waiting in the approval inbox shortly after the email arrives |
| Failure handling | Provider failures are stored in `poll_error` and shown to the organization, and the next poll tries again; the cursor stops at the last message handled, so excess messages are picked up later rather than lost; messages from the connected account itself and from bots are skipped, so a workflow cannot trigger itself; a prompt-injection attempt in the email cannot cause an external action without an approval (Chapter 24) |

## What the case studies show

Table: Evidence level per case study

| # | Case study | Evidence | Main dependency to go live |
| --- | --- | --- | --- |
| 1 | Research → follow-up | Partly recorded, partly tested | Supervisor run; Google or Microsoft connection |
| 2 | Finance analysis | Tested | Ledger data |
| 3 | Marketing campaign | Tested | Manual publishing |
| 4 | Knowledge retrieval | Tested | Uploaded documents |
| 5 | Customer follow-up | Tested | — |
| 6 | Scheduled briefing | Hypothetical | Figures check for tasks |
| 7 | BNI referral | Tested parts, hypothetical whole | Referral data |
| 8 | Inbound email | Tested (mocked) | OAuth app and connection |

> **Analysis.** The eight studies follow one pattern. Reading is free, writing is held, and sending is held and bound to the exact content. What varies is not the safety model but how much of each scenario has been seen to work outside tests. The next evidence to collect is therefore not new features. It is live runs of the Supervisor, of a connected mailbox and of a scheduled workflow, recorded the same way as the runs of 2026-12-08.
