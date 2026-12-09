# Marketing Intelligence

Marketing is the area where generative AI is most often used today — and where the risk of publishing something unreviewed is most visible. NEXUS AI's marketing module lets agents research and draft freely, but makes review a **database-enforced** step: content can only be approved, scheduled or published while it is exactly the content that an admin approved.

## Data model

Table: Marketing tables (`models/marketing.py`)

| Table | Purpose | Key fields |
| --- | --- | --- |
| `marketing_campaigns` | A campaign with objective, dates and budget | `status` (`planned`, `active`, `completed`, `archived`), `budget_minor`, `currency`, start and end dates |
| `marketing_content` | A piece of content on one channel | `channel`, `title`, `body`, `status`, `content_hash`, `approved_hash`, `approved_by_id`, `approved_at`, `review_note`, `scheduled_for`, `published_at`, `published_url`, `agent_name`, `task_id` |
| `marketing_results` | Results that people recorded for published content | `period_start`/`period_end`, `impressions`, `clicks`, `conversions`, `spend_minor`, `currency`, `source`, `note` |

Channels are `email`, `blog`, `linkedin`, `x`, `facebook`, `instagram`, `newsletter` and `other`.

## The content lifecycle

![Marketing content states: idea → draft → in_review → approved → scheduled → published, with cancelled reachable from any state before publication; editing approved or scheduled content returns it to draft; a rejected review returns it to draft with a note. Only admins approve. Source: `apps/api/app/services/marketing.py`, migration `20261206_0010_marketing.py`.](../diagrams/svg/new-marketing-content-states.svg "Marketing content states")

Content moves **idea → draft → in_review → approved → scheduled → published** (or `cancelled`). The rules are short and strict:

1. **Only admins approve** (`POST /content/{id}/review`); members draft, submit and schedule.
2. **Approval is bound to a hash.** `content_hash` is SHA-256 over the channel, title and body (joined with a separator character). On approval, the reviewer's view is recorded as `approved_hash`.
3. **Editing undoes approval.** Changing approved or scheduled content returns it to `draft`; it must be reviewed again.
4. **The database enforces it.** A check constraint refuses any row in `approved`, `scheduled` or `published` state unless `approved_hash = content_hash` and `approved_at` is set:

```sql
CHECK (status NOT IN ('approved', 'scheduled', 'published')
       OR (approved_hash = content_hash AND approved_at IS NOT NULL))
```

Even a bug in the service layer, or a manual SQL update, cannot produce "approved" content that differs from what was approved (`test_database_refuses_approval_for_changed_content`).

This is the same idea as the payload-bound approval of agent actions (Chapter 11), applied to human-facing content: **an approval is for exact content, not for an item**.

## NEXUS AI does not publish

The service's header is explicit: *"NEXUS does not post to social networks or send email itself. 'Published' records that a person published the approved content, with when and where."* Marking content published (`POST /content/{id}/published`) records the time and, optionally, the URL. Results — impressions, clicks, conversions, spend — are **entered by people with their source**; nothing is estimated or fetched from ad platforms.

![The Marketing page: campaigns with budgets and status, the content calendar with each item's state, review actions for admins, and recorded results with sources. Captured from the local development build on 2026-12-08 (dark theme).](../assets/screenshots/18-1-marketing.png "Marketing page")

> **Analysis.** Not publishing is a deliberate scope decision, not a gap to apologise for. Direct posting would require OAuth connections to each social network, platform-specific formatting and a much larger security surface. For a small team, the time-consuming part is drafting and getting agreement; NEXUS AI covers that and leaves the final click to a person. The EU AI Act's transparency rules for AI-generated content (Article 50 [E106]) also favour a human publishing step.

## What agents can do

Table: Marketing tools

| Tool | Level | What it does |
| --- | --- | --- |
| `marketing.list_campaigns` | 0 | Campaigns with objective, dates, budget, content counts and recorded results |
| `marketing.list_content` | 0 | Up to 30 content items, newest first, optionally by campaign, status or text |
| `marketing.campaign_performance` | 0 | Results people recorded for a campaign's published content, with their sources |
| `marketing.draft_content` | 1 | Saves content as a **draft** on the Marketing page, labelled as written by the agent |
| `web.search`, `web.fetch` | 0 | Research (Anthropic server-side tools, Claude models only — Chapter 9) |

An agent's draft enters the lifecycle at `draft` with `agent_name` and `task_id` set. Even the act of saving a draft is Level 1, so by default it needs an approval; after that, the content still has to pass the admin review above before it can be scheduled. A marketing post written by an agent therefore passes **two** human checkpoints before it can be marked published — unless an admin has enabled automatic Level 1 actions, in which case it still passes one.

> **Internal evidence.** `tests/integration/test_marketing.py` contains seven tests: `test_campaigns_and_permissions`, `test_review_is_bound_to_the_approved_content`, `test_database_refuses_approval_for_changed_content`, `test_cancel_and_delete`, `test_calendar_results_and_overview`, `test_marketing_is_isolated_per_organization` and `test_marketing_agent_reads_and_drafts_with_approval`. No live marketing agent run was recorded for this book; the Marketing page was captured with data entered through the interface.

## Overview and calendar

`GET /marketing/overview` summarises campaigns by status, content by state, what is scheduled next and recorded results. The content list doubles as a calendar of scheduled items. Performance figures are only ever sums of what people entered, with the source shown beside them.

## Status

Table: Marketing capabilities and their status

| Capability | Status |
| --- | --- |
| Campaigns, content lifecycle, calendar | Implemented and verified |
| Hash-bound approval enforced by the database | Implemented and verified |
| Agent research, reading and drafting (Level 1) | Implemented and verified (tests); live run not recorded |
| Recorded results with sources | Implemented and verified |
| Direct posting to social networks / email platforms | Not implemented (by design) |
| Automatic import of ad and analytics results | Proposed future enhancement |
| Brand-voice guidelines from the knowledge base | Partially implemented (the agent can search knowledge; there is no dedicated brand profile) |
