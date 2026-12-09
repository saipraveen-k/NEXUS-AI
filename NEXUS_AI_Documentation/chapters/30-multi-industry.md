# Multi-Industry Applications

NEXUS AI's modules — CRM, finance, knowledge, marketing, operations — are generic, which makes the platform applicable across many kinds of small business. Generic is not the same as ready to use, though: a consultancy and an online shop ask agents very different questions. **Industry packs** close part of that gap by giving an organization a starting set of agents and workflows shaped to its type of business. This chapter describes the packs that exist, discusses how the platform fits other industries, and is explicit about which applications are tested and which are only plausible.

## Industry packs

`agents/industry.py` defines four packs; `services/industry.py` applies them. The header of the definitions file sets the rules: applying a pack copies built-in agent templates **with a short industry focus appended** to their instructions and creates workflows that run **only when someone starts them**. Nothing runs on a schedule or reacts to outside events until an admin changes the trigger; every external write still goes through approvals; **packs contain no sample business data**.

Table: Industry packs (`agents/industry.py`)

| Pack | For | Agents (focus added) | Workflows (manual trigger) |
| --- | --- | --- | --- |
| Professional services | Consultancies, agencies and firms selling expertise by project or hour | Sales (qualify on budget, decision-maker, scope, timing); Customer Success (scope creep, slipping deadlines); Finance (overdue receivables, utilisation) | *Qualify a new enquiry* (assess, then draft a reply proposing a discovery call); *Receivables review* (list overdue invoices exactly, then draft polite reminders) |
| E-commerce | Online shops | Customer Success, Marketing, Operations | *Triage a customer message*; *Campaign brief* |
| Software (SaaS) | Subscription software companies | Sales, Customer Success, Executive | *Churn risk review*; *Weekly leadership summary* |
| Real estate agency | Agencies selling and letting property | Sales, Marketing, Compliance | *Listing description*; *Buyer enquiry reply* |

Applying a pack is an **admin** action, checked against the plan's limits first. Applying it again reuses existing agents and skips workflows that already exist, and the action is audited (`industry_pack.applied`). Agents and workflows created by a pack record their origin (`source = "industry:<key>"`). Two integration tests cover packs. There is no separate "industry" field on the organization: a pack is a one-time starting point, not a mode.

> **Analysis.** The packs show a sound approach: domain knowledge enters as *instructions* and *workflow shape*, not as new code paths. Every pack agent still uses the same tools, policy and approvals, so adding an industry adds no new risk surface. The cost is that the packs are thin — a sentence or two of focus per agent — and their effect on answer quality has not been measured (Chapter 28, Study 1).

## Fit with other industries

The table below assesses, by analysis only, how well today's platform fits common small-business sectors. "Fit" means the existing modules and tools cover the core back-office work; it does not mean the platform has been used in that sector.

Table: Indicative fit by sector (author's analysis, not tested with users)

| Sector | Useful today | Main gaps |
| --- | --- | --- |
| Professional services (consulting, agencies, accounting firms) | CRM, receivables, knowledge (proposals, policies), approvals for client email | Time tracking, project management |
| Real estate | Contacts, listing descriptions, buyer replies, compliance review | Property listings database, portal integrations |
| E-commerce | Customer replies, campaign drafts, finance summaries | Shop platform integration (orders, products, returns) |
| SaaS | Pipeline, churn review from interactions, leadership summaries | Product-usage data, billing system integration |
| Trades and home services | Follow-ups, quotes as invoices, referral tracking | Scheduling and dispatch, mobile use |
| Healthcare and legal | Knowledge search over policies, drafting | Regulatory requirements (health data, privilege) not assessed; **not recommended** without a compliance review |
| Hospitality and retail | Marketing content, supplier expenses | Point-of-sale and booking integrations |
| Networking-driven businesses | Referral tracking and summaries (Chapter 29) | Referral matching |

> **Analysis.** The pattern is consistent: NEXUS AI fits the *back office* of most small businesses — customers, money, documents, communication — and lacks the *front office* system specific to each sector (the shop, the booking calendar, the property portal, the practice-management system). The product strategy implied is to integrate with those systems rather than replace them, as it already does with HubSpot and QuickBooks.

## Regulated sectors

Some sectors carry obligations the platform has not been assessed against: health data (for example HIPAA in the United States or special-category data under the GDPR), legal privilege, financial advice rules, or the EU AI Act's requirements for high-risk systems, whose Annex III deadline was moved to 2 December 2027 by the Digital Omnibus [E107]. NEXUS AI's human oversight and logging map naturally onto the AI Act's Article 14 duties [E105], but **no compliance assessment has been carried out**, and the book makes no claim of suitability for regulated use.

## Status

Table: Multi-industry capabilities and their status

| Capability | Status |
| --- | --- |
| Four industry packs with focused agents and manual workflows | Implemented and verified (2 integration tests) |
| Sector-specific integrations (shops, booking, property portals) | Not implemented |
| Pack effect on answer quality | Not measured |
| Additional packs (trades, hospitality, healthcare) | Proposed future enhancement |
