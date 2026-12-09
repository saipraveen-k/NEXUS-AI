# Applications for Referral Networks (BNI)

Many small businesses win much of their work through referrals — from customers, partners and structured networking groups. BNI (Business Network International) is a well-known example: members meet regularly in local "chapters" and pass referrals to one another. NEXUS AI's CRM was designed with this way of working in mind; the code itself refers to "BNI-style" referrals. This chapter describes what the platform supports for referral-driven businesses today, how agents can help, and what would need to be built for deeper network features.

> **Analysis.** NEXUS AI has no connection with, endorsement from or integration with BNI. "BNI" is used in the code and here only as a familiar example of a referral network. Nothing in this chapter describes BNI's own systems or rules, and no statistics about BNI or referral networks are claimed; none were verified in the research for this book.

## What is implemented

> **Internal evidence.** `models/crm.py` describes the referral table as "a referral given to or received from a partner (for example a BNI chapter member)". The route module, the Sales Agent's instructions, the `crm.referral_summary` tool description and the web forms all use BNI chapters as their example.

![Referral flow in NEXUS AI: a referral given or received at a chapter meeting is recorded with its direction, partner, referred contact, status and amount; its status moves from open to contacted to converted (with the amount of business recorded) or closed-lost; the referral summary computes per-partner counts and converted value; Sales and Executive agents answer questions from that summary. Referral matching and complementary-business discovery are proposed, not implemented. Source: `apps/api/app/models/crm.py`, `services/crm.py` (`referral_summary`).](../diagrams/svg/new-bni-referral-flow.svg "Referral flow")

Table: Referral features in the CRM

| Feature | Implementation |
| --- | --- |
| Record a referral | `referrals` row: `direction` (`given` / `received`), `partner_contact_id` (the member who gave or received it), `referred_contact_id` (the prospect), `chapter` (free text, e.g. "BNI Downtown"), `status`, `amount_minor` + `currency`, `referred_on`, `notes` |
| Track progress | Status `open` → `contacted` → `converted` or `closed_lost` |
| Partners as contacts | Partners are ordinary contacts, typically at stage `partner`; a contact's source can be "BNI" |
| Referral summary | `GET /referrals/summary` and the `crm.referral_summary` tool: given and received counts per partner, converted received referrals, and the **value of business** from converted referrals in each direction, per currency |
| Human-only recording | Agents cannot create referrals: "Referrals are recorded by people on the Sales page, not by agents." |

The last rule matters in a networking context. A referral is a social commitment between members; the platform keeps recording it a human act, while agents help with everything around it.

## How agents help a referral-driven business

Table: Referral tasks that the current agents can perform

| Request | Agent and tools | Output |
| --- | --- | --- |
| "Who has given us the most referrals this year, and how much business did they bring?" | Sales Agent → `crm.referral_summary` | Ranked partners with exact counts and converted value |
| "Which referrals are still open after two weeks?" | Sales Agent → `crm.search_contacts`, `crm.get_contact` | List with dates and next steps |
| "Draft a thank-you note to Priya for the referral that converted" | Sales Agent → `crm.get_contact` → `drafts.create` | Email draft held for approval |
| "Prepare my one-minute pitch for this week's meeting from our recent wins" | Marketing or Sales Agent → `crm.pipeline_summary`, `knowledge.search` | Draft text (no external action) |
| "Remind me to follow up with each new referral within 48 hours" | Workflow on a schedule → Sales Agent → `crm.follow_ups`, `crm.set_follow_up` | Follow-up dates (Level 1) |
| "How are referrals contributing to revenue this quarter?" | Executive Agent → `executive.overview` (includes the referral summary) | Briefing with exact figures |

> **Analysis.** The rows above are possible with today's code; none has been run live for this book, and the names are illustrative. Their value lies in turning referral activity that is often kept in notebooks or spreadsheets into exact, queryable records — and then letting an agent answer questions about it without inventing numbers. The Sales Agent's instructions explicitly forbid fabricating "referral, customer or deal information".

## What a referral-network edition would add

These are **proposed future enhancements**; none is implemented.

1. **Referral matching.** Suggest which partner could use a referral, based on the partner's business category and the prospect's needs recorded in notes. This requires a structured partner profile (industry, ideal customer), which does not exist yet.
2. **Complementary-business discovery.** Identify categories missing from a chapter's membership from the organization's won deals — a sales-development aid for the member.
3. **Meeting preparation.** A scheduled workflow before each meeting that summarises referrals given and received since the last one, open referrals needing an update, and thank-you notes to send — all as drafts.
4. **Two-sided records.** Today a referral exists only in the recording organization. If both members used NEXUS AI, a referral could be shared between their organizations with consent — a cross-tenant feature that would need careful design under the RLS model (Chapter 22).
5. **Chapter-level reporting.** Aggregates for a chapter as a whole would need a new tenant type (the chapter) and explicit consent from each member organization.

## Status

Table: Referral-network capabilities and their status

| Capability | Status |
| --- | --- |
| Referral records with direction, partner, chapter, status and value | Implemented and verified (`test_referrals_and_summary`; web tests) |
| Referral summary for people and agents | Implemented and verified |
| Agent help: summaries, follow-ups, thank-you drafts | Implemented and verified at the tool level; live runs not recorded |
| Referral matching, discovery, meeting preparation | Proposed future enhancement |
| Shared referrals between organizations, chapter-level reporting | Proposed future enhancement (requires cross-tenant design) |
