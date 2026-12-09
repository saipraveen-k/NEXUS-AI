# Customer Intelligence

Winning a customer is the Sales module's job; keeping one is Customer Intelligence's. In NEXUS AI this is not a separate database but a **view of the CRM** focused on contacts at the *customer* stage, together with a Customer Success Agent that reads their history, notices follow-ups that are due and prepares replies for a person to send.

## The Customer Intelligence page

![The Customer Intelligence page: the list of contacts at the Customer stage with last contact and open deals, and the follow-ups panel with a window from "due today" to 90 days and overdue items first. The page states that everything comes from the organization's own records and that agent-written notes are labelled. Captured from the local development build on 2026-12-08 (dark theme).](../assets/screenshots/15-1-customers.png "Customer Intelligence page")

The page (`app/(app)/intelligence/customers/page.tsx`, `components/crm/customers-view.tsx`) has two parts.

**Customers.** A table of contacts whose stage is `customer`, reusing the CRM's contact table and detail dialog. Opening a customer shows their details, deals, referrals and the full **interaction history**, in which entries written by an agent are labelled with the agent's name. New contacts created here default to the customer stage. If there are none, the page says so and explains how to add one, rather than showing example rows.

**Follow-ups due.** A list of contacts whose `next_follow_up_on` falls within a chosen window (due today, or the next 7, 30 or 90 days), with **overdue** follow-ups first and marked as such (`GET /follow-ups?days=`). The same query powers the `crm.follow_ups` tool, so a person and an agent see the same list.

The page's header states the principle: *everything here comes from your own records; agent-written notes are labelled.*

## The Customer Success Agent

Table: Customer Success Agent template (`agents/templates.py`)

| Attribute | Value |
| --- | --- |
| Description | Analyzes interactions, drafts support replies and flags retention risks |
| Responsibilities | Analyze customer interactions; prepare support responses; identify follow-up needs; recommend retention actions |
| Tools | `crm.search_contacts`, `crm.get_contact`, `crm.follow_ups` (Level 0); `knowledge.search` (Level 0); `crm.log_interaction`, `crm.set_follow_up`, `drafts.create` (Level 1) |
| Key instruction | Draft "empathetic and accurate support replies (never promising refunds, discounts or deadlines yourself)" and flag churn signals "with the evidence behind them" |

The instruction about refunds, discounts and deadlines is a business rule expressed in the prompt. It is a sensible default — commitments with financial or legal weight belong to people — but it is a **model behaviour**, not a code guarantee. The code guarantee is different and stronger: the Customer Success Agent has **no send tool** at all — it can only save a draft (Level 1, approval by default) for a person to send, and any agent that does have a send tool needs a person's approval of the exact message (Level 2).

## Typical uses

Table: Customer workflows supported today

| Need | How it is done | Evidence class |
| --- | --- | --- |
| "Who should we follow up with this week?" | Task to the Customer Success Agent → `crm.follow_ups` | Implemented and verified (tool tests) |
| Summarise a customer's history before a call | `crm.get_contact` → answer with cited interactions | Implemented and verified (tool tests) |
| Answer a customer question from the policy documents | `knowledge.search` → `drafts.create` (approval by default) → a person sends | Implemented and verified (tool tests); live run not recorded |
| Record the outcome of a call | Person logs it on the page, or the agent proposes `crm.log_interaction` (Level 1, approval by default) | Implemented and verified |
| Schedule the next touchpoint | `crm.set_follow_up` (Level 1) | Implemented and verified |
| Automatic daily follow-up digest | A scheduled workflow (Chapter 12) whose step asks the agent for due follow-ups | Implemented; not configured in the demo |

## Retention risk: what exists and what does not

The product brief speaks of "identifying churn risk". The honest position is:

- **Implemented:** the agent can read a customer's interactions, deals and follow-ups and, as instructed, point out signals such as a long silence, a lost deal or an overdue follow-up — *with the evidence*, because every fact it cites comes from a tool result visible in the Command Center.
- **Not implemented:** any churn score, health score, usage-based signal, support-ticket integration or NPS data. There is no model trained on customer outcomes, and no customer-health field in the database.

> **Analysis.** Retention analytics in mature customer-success tools rely on product-usage and support data that a small business usually does not have in one place. NEXUS AI's approach — an agent reasoning over the interaction history the team already records, with citations — is appropriate to that reality, but its quality depends entirely on how consistently the team logs interactions. A future health score (Chapter 41) should be a transparent, rule-based calculation that a person can inspect, in keeping with the platform's preference for deterministic figures.

## Status

Table: Customer Intelligence capabilities and their status

| Capability | Status |
| --- | --- |
| Customer list, detail and labelled interaction history | Implemented and verified |
| Follow-ups due with overdue first | Implemented and verified |
| Customer Success Agent with read tools, Level 1 notes and approved drafts | Implemented and verified (tests); live run not recorded |
| Support inbox integration (beyond Gmail/Outlook triggers) | Not implemented |
| Customer health / churn score | Proposed future enhancement |
