# Positioning and Go-to-Market

This chapter proposes how NEXUS AI could be positioned and brought to market. Like Chapter 36, it is a set of **hypotheses and a plan to test them**; there is no market traction to report. It builds on the problem evidence of Chapter 2 and the competitor comparison of Chapter 27.

## The market context

> **External evidence.** Official statistics put AI use at roughly one firm in five, and small firms use AI far less than large ones: in the EU in 2025, 17 % of small enterprises used AI against 55 % of large ones [E127][E128]; US Census Bureau survey data show adoption rising but concentrated in larger firms [E123][E124]. Meanwhile 41 % of US small businesses run six or more technology platforms [E136], and research on application switching documents the time lost toggling between tools [E146].

> **Analysis.** The gap between small and large firms is not mainly a gap in access to models — they are cheap and widely available — but in the ability to connect AI to the business's own data and processes safely. That is the space NEXUS AI is designed for.

## Positioning statement (hypothesis)

> For owner-managed businesses of roughly 2–50 people **who** lose hours each week assembling information from email, spreadsheets and accounting to follow up with customers and keep the books in order, **NEXUS AI is** a governed AI workforce **that** prepares sales follow-ups, customer replies, receivables reminders, marketing drafts and executive briefings from the business's own records. **Unlike** general chat assistants, it works on exact business data; **unlike** automation tools and agent frameworks, every external action waits for a person's approval of the exact content, and all data stays isolated per organization.

Table: Messages and the evidence behind them

| Message | Evidence in the product |
| --- | --- |
| "Your agents prepare; you approve." | Level 2 approvals bound to the payload (Chapter 11) |
| "Real numbers, never invented." | Integer money, exact tools, figures check (Chapters 17, 20) |
| "See everything your agents did." | Command Center timelines (Chapter 13) |
| "Your data, isolated." | RLS multi-tenancy, self-hosting option (Chapter 22) |
| "Works with the tools you have." | Gmail, Outlook, Slack, HubSpot, QuickBooks (Chapter 25) — once OAuth apps are registered |

Claims to **avoid** until evidence exists: time saved, productivity gains, accuracy rates, customer numbers, security certifications, and "production-ready".

## Target segments (hypotheses)

Table: Candidate beachhead segments

| Segment | Why it may fit | What would need to be true | Fit evidence today |
| --- | --- | --- | --- |
| Professional-services firms (consultancies, agencies, bookkeepers) | Relationship-driven sales, invoices and receivables, documents | Owners value prepared follow-ups and receivables reminders | Industry pack exists; not tested with users |
| Referral-network members (e.g. BNI-style groups) | Referral tracking is built in; members are concentrated and talk to each other | Members keep referral records and would share a tool | Referral features exist (Chapter 29) |
| Small SaaS and e-commerce teams | Comfortable with software; churn and campaign work | Integrations with their platforms (not built) | Packs exist; integrations missing |
| Managed-service providers and agencies serving SMBs | Multi-tenancy lets one provider serve many clients | A partner programme and white-labelling (not built) | Architecture supports it |

## Go-to-market plan (proposed)

**Phase 0 — Make it sellable.** Complete the production checklist (Chapter 34), register OAuth apps, connect billing, write privacy terms and data-processing agreements, and run a security review.

**Phase 1 — Design partners.** Recruit 5–10 businesses from one segment for a free pilot of 8–12 weeks, each with one or two workflows (for example *Receivables review* and *Qualify a new enquiry*). Measure: approvals requested, approved and rejected; time from request to decision; tasks per week; and the owner's own estimate of time saved (reported as their estimate, not as a measured result).

**Phase 2 — Paid pilot.** Convert willing partners to paid plans at the hypothesis prices of Chapter 36, and test willingness to pay with at least two price points.

**Phase 3 — Channel.** If a segment responds, reach it through its existing communities (professional associations, referral networks, accounting and bookkeeping partners) rather than paid advertising; offer a partner edition for agencies that manage several client organizations.

Table: Metrics to test the hypotheses

| Hypothesis | Metric | Signal |
| --- | --- | --- |
| Businesses want prepared work | Weekly tasks per active organization; repeat usage after week 4 | Sustained use |
| Approval is acceptable, not a burden | Approval rate; median decision time; rejected-then-reworded rate | High approval rate with fast decisions |
| Agents prepare the right action | Share of approvals approved unchanged | Rising over the pilot |
| Willingness to pay | Conversion from pilot to paid; chosen tier | Payment at the tested price |
| Trust | Share of organizations enabling automatic Level 1 actions | Growing trust over time |

## Risks

- **Suite bundling.** Customers of Microsoft 365, HubSpot or Salesforce may get "good enough" agents inside tools they already pay for [E9][E14][E1].
- **Education cost.** "Approvals" and "agents" need explaining to non-technical owners.
- **Integration breadth.** Prospects may expect connectors that do not exist.
- **Trust in a new vendor** without certifications or a track record.

> **Analysis.** The product's most defensible position is not "more AI" but "AI you can safely let near your customers and your books". That message is credible only if every claim is backed by visible behaviour — which is why the evidence column in the table above matters more than the slogans.
