# The Business Problem

This chapter describes the problem NEXUS AI is designed to address, using external evidence where it exists and labelling the rest as analysis. It does not claim that NEXUS AI has solved these problems for any customer: the platform has no customers yet. It explains why the problems exist, why the usual remedies fall short, and which design decisions in NEXUS AI respond to each.

## A day in a small business

Consider a ten-person professional-services firm. Its contacts live in a CRM or a spreadsheet; its invoices in accounting software; its proposals and policies in a shared drive; its conversations in email and chat; its marketing plans in a calendar or a slide deck. The owner wants to know three things on Monday morning: *Which deals need attention? Is cash coming in? Did anything fall through the cracks last week?* Answering them means opening four tools, exporting two reports and remembering who promised to call whom.

None of this is unusual, and none of it is solved by adding one more tool. The evidence below shows the scale of the pattern.

## Disconnected business tools

> **External evidence.** The US Chamber of Commerce's 2026 *Empowering Small Business* report finds that **41% of US small businesses use six or more technology platforms**, up nine points in a year [E136]. Zylo's 2026 SaaS Management Index — a vendor study drawn from its own customers, mostly larger firms — reports a median SaaS spend of **$9,455 per employee** and **36% of licences unused** [E145]. A Harvard Business Review study of 137 users at three Fortune 500 companies counted about **1,200 application toggles a day**, costing just under four hours a week, or roughly 9% of working time [E146] (the article is paywalled; the figures were confirmed through search summaries only).

The enterprise samples overstate the number of applications a small firm runs, but the mechanism is the same: each tool holds part of the picture, and a person carries the context between them.

## Fragmented customer information

When customer facts are split across a CRM, an inbox and an accounting system, three things go wrong. People ask the same customer the same question twice. Nobody sees that a "hot" lead is also an overdue debtor. And when a team member leaves, the relationship history leaves with them.

> **Analysis.** NEXUS AI responds by keeping contacts, deals, interactions, follow-ups and referrals in one tenant-scoped schema (`contacts`, `deals`, `interactions`, `referrals`; migration `0008`), with interactions append-only so history cannot be silently rewritten (`apps/api/app/services/crm.py`). The HubSpot import adds contacts and deals from an existing CRM without overwriting local edits ("add and fill only", Chapter 25).

## Repetitive manual work

Much small-business work is reading, summarising and drafting: reading an enquiry, checking whether the sender is already a customer, drafting a reply, logging that the reply was sent, setting a reminder. Each step is easy; together they consume the day.

> **External evidence.** Asana's *Anatomy of Work* index reported that knowledge workers spend 58–60% of their time on "work about work" [E148]. This is a self-reported vendor figure from an older survey and is cited only to show that the category is widely recognised.

> **Analysis.** The agent templates in NEXUS AI target exactly this layer: reading records (Level 0 tools), drafting replies (Level 1 `drafts.create`) and proposing — but not performing — external sends (Level 2). The *reading* is automated; the *deciding* stays with a person.

## Missed sales opportunities and delayed follow-ups

Follow-ups are the classic failure point of a small sales process: the promise to "call back next Tuesday" lives in someone's head or calendar and is easily lost. Referral-driven businesses face a related problem — they often cannot say which partners send them the most valuable work, or which referrals they themselves owe.

> **Internal evidence.** NEXUS AI stores a follow-up date on each contact (`contacts.next_follow_up_on`; tools `crm.follow_ups`, `crm.set_follow_up`) and records referrals with direction, partner, status and value (`referrals`; tool `crm.referral_summary`). Overdue follow-ups appear on the Sales Intelligence page and are available to the Sales, Customer Success and Executive agents.

## Poor coordination

In a team of five to fifty, coordination failures are mostly invisible: two people reply to the same customer, an approval sits in someone's inbox for a week, a scheduled job silently stops. Larger firms have operations staff to watch for this; small firms usually do not.

> **Internal evidence.** The Operations Intelligence module (`apps/api/app/services/operations.py`) computes task health, workflow health and approval backlog from the platform's own tables and applies explicit rules (for example, approvals waiting longer than a threshold) to produce findings. Chapter 19 documents the rules.

## Lack of business intelligence

Small firms rarely have a data warehouse or an analyst. What they need is not dashboards for their own sake but short, reliable answers: *What did we earn last month? Which invoices are overdue? What is in the pipeline?* The risk with AI-generated answers is that a language model can produce a confident, plausible number that is wrong.

> **External evidence.** Research on attribution and factual precision in language models — ALCE [E77], FActScore [E79], RARR [E80] and Self-RAG [E81] — treats unsupported claims as a central failure mode and measures them probabilistically.

> **Analysis.** NEXUS AI takes a stricter, narrower approach for numbers. Every figure shown on the finance, executive and operations pages is computed by deterministic SQL over integer minor units (`apps/api/app/core/money.py`). Executive briefings are written by an agent from a hashed fact sheet, and the service then checks every number in the briefing against that fact sheet, flagging any that do not appear (`unverified_numbers` in `apps/api/app/services/executive.py`). Chapter 17 and Chapter 20 explain the mechanism.

## Unstructured knowledge

Price lists, service descriptions, onboarding checklists and policies sit in documents that nobody can search quickly. When a customer asks a question, the answer exists but is hard to find.

> **Internal evidence.** The Knowledge module accepts text, Markdown, CSV, PDF (text-based, no OCR) and DOCX uploads up to 2 MB, splits them into sections, indexes them with PostgreSQL full-text search and returns ranked passages with document and section citations (`apps/api/app/services/knowledge.py`; tool `knowledge.search`). Semantic (vector) search is **planned, not implemented** (Chapter 16).

## Operational inefficiencies and limited automation

Small firms do automate — with Zapier-style integration tools, scheduled reports and email rules — but these automations are brittle: they move data between tools without understanding it, and they cannot handle a message that does not fit the expected shape.

> **External evidence.** Among EU enterprises that considered AI but did not use it, **70.89% cited a lack of relevant skills, 52.52% legal uncertainty and 48.83% data-protection concerns** [E128]. Six in ten US small businesses fear compliance costs from a patchwork of state AI and privacy laws [E136].

These barriers matter more than the technology. A small business that cannot hire an AI engineer needs pre-configured agents; a business worried about legal exposure needs evidence of what the AI did and who approved it; a business worried about data protection needs to know where its data goes and which provider processes it.

## Why conventional software and chatbots fall short

Table: How common approaches address the problems above (analysis)

| Approach | What it does well | Where it stops |
| --- | --- | --- |
| Separate SaaS tools (CRM, accounting, docs) | Mature, specialised records | Context is split across tools; people carry it between them |
| All-in-one suites | One vendor, one login | Expensive per seat; AI features often priced separately (Chapter 27) |
| Integration platforms (Zapier, Make, n8n) | Move data between tools on triggers | Rule-based; AI steps added recently; approval mechanics vary (Chapter 27) |
| General-purpose AI chat assistants | Strong language ability; drafting and summarising | Cannot see the business's records unless pasted in; no audit trail; no organizational permissions |
| Agent frameworks (CrewAI, LangGraph) | Powerful building blocks | A business must build, host and secure the product itself, including tenant isolation [E34][E39] |

> **Analysis.** A chatbot that cannot see the CRM gives generic answers. A chatbot that *can* see the CRM and *can* act — send the email, update the deal — creates a new risk: an agent that acts wrongly at machine speed. The literature calls this *excessive agency* (OWASP LLM06 [E91]) and documents how untrusted content such as an inbound email can redirect an agent (indirect prompt injection [E97]). The design problem is therefore not "add AI" but "add AI that can use the business's data and is structurally prevented from acting without consent".

## The requirements this implies

From the problems above, this book derives six requirements that the rest of the platform can be measured against. They are the authors' synthesis, not a specification found in the repository.

Table: Requirements derived from the business problem and where NEXUS AI addresses them

| # | Requirement | Where NEXUS AI addresses it | Chapter |
| --- | --- | --- | --- |
| R1 | One shared, tenant-isolated business record | CRM, finance, marketing, knowledge tables with RLS | 14–18, 22 |
| R2 | Agents that read that record through narrow, permissioned tools | 38 registered tools, per-agent allowlists | 7, 10 |
| R3 | No consequential action without a person's informed consent | Action levels and payload-bound approvals | 11 |
| R4 | Numbers that are computed, not generated | Integer money, deterministic summaries, briefing number check | 17, 20 |
| R5 | A complete, tamper-resistant record of what happened | Run events, tool calls, append-only audit log | 10, 21 |
| R6 | Usable without an AI engineer | Templates, industry packs, Agent Studio, workflows | 7, 12, 21 |

The following chapters show how far each requirement is met today, and where it is not.
