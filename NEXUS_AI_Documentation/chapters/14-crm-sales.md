# CRM and Sales Intelligence

The CRM is the business memory that most agents depend on. The Sales, Customer, Research and Executive agents all read it; the Sales Agent also writes to it in small, controlled ways. This chapter describes the data, the screens, the agent tools and the rules that keep agent access to customer records safe.

## Data model

The CRM lives in `models/crm.py` and four tables, all with an `organization_id` and protected by row-level security (Chapter 22).

Table: CRM tables

| Table | Purpose | Key fields |
| --- | --- | --- |
| `contacts` | People and companies the business deals with | `full_name`, `email`, `phone`, `company`, `job_title`, `stage`, `source`, `notes`, `next_follow_up_on`, `owner_id`, `external_source` / `external_id` (for imports) |
| `deals` | Sales opportunities, each linked to a contact | `title`, `stage`, `amount_minor` (integer minor units), `currency`, `expected_close_on`, `closed_at`, `lost_reason`, `owner_id` |
| `interactions` | The history of contact with a person | `kind`, `occurred_at`, `summary`, `recorded_by_agent`, `task_id` |
| `referrals` | Referrals given to or received from partners | `direction`, `partner_contact_id`, `referred_contact_id`, `chapter`, `status`, `amount_minor`, `referred_on`, `notes` |

Table: CRM enumerations

| Enumeration | Values |
| --- | --- |
| Contact stage | `lead`, `prospect`, `customer`, `former_customer`, `partner` |
| Deal stage | `new`, `qualified`, `proposal`, `negotiation`, `won`, `lost` |
| Interaction kind | `note`, `call`, `meeting`, `email`, `referral` |
| Referral direction | `given`, `received` |
| Referral status | `open`, `contacted`, `converted`, `closed_lost` |

Two design choices are worth noting. **Money is stored as integers in minor units** (cents) with an explicit three-letter currency, never as floating-point numbers, so totals are exact and never mix currencies silently. And every interaction written by an agent records **which agent** wrote it (`recorded_by_agent`) and **which task** (`task_id`), so a person can always trace an entry in a customer's history back to the run that created it. Interactions are **append-only**: the database refuses any edit to them — the update policy is dropped and `UPDATE` is revoked from the application role (`test_interactions_are_append_only`) — so a customer's history cannot be quietly rewritten by a person or an agent. Only an admin can delete an entry.

## The Sales page

![The Sales page of the demo organization: contacts with stage and next follow-up, the deal pipeline by stage with totals, and the referrals panel. Captured from the local development build on 2026-12-08 (dark theme).](../assets/screenshots/14-1-sales.png "Sales page")

The Sales page brings contacts, deals and referrals together. People with the **member** role or above can create and edit records; only **admins and owners** can delete them. The rule is stated in the route module's header and enforced twice — by the route dependency (`AdminDep` on the three delete endpoints) and by row-level security in the database.

Table: CRM API endpoints (`api/v1/routes/crm.py`)

| Method and path | Purpose | Minimum role |
| --- | --- | --- |
| `GET /contacts`, `GET /contacts/{id}` | List (paginated, searchable by stage) and detail with history | viewer |
| `POST /contacts`, `PATCH /contacts/{id}` | Create, edit | member |
| `DELETE /contacts/{id}` | Delete | admin |
| `POST /contacts/{id}/interactions` | Log an interaction | member |
| `GET /follow-ups` | Contacts with follow-ups due | viewer |
| `GET /deals`, `POST /deals`, `PATCH /deals/{id}`, `DELETE /deals/{id}` | Deals (delete: admin) | viewer / member / admin |
| `GET /pipeline` | Pipeline summary | viewer |
| `GET /referrals`, `POST /referrals`, `PATCH`, `DELETE` | Referrals (delete: admin) | viewer / member / admin |
| `GET /referrals/summary` | Referral totals by direction, status and partner | viewer |

## The pipeline summary

The pipeline summary (`services/crm.py` `pipeline_summary`) is computed in SQL by grouping deals by stage **and currency**. For each stage it returns the number of deals, how many have no amount (`unpriced`), and exact totals per currency. It also returns the open count and totals (stages `new` to `negotiation`), the won and lost counts, and the **win rate** — won ÷ (won + lost), or *no value* when no deal has closed yet, rather than a misleading 0 %.

> **Analysis.** Reporting unpriced deals and per-currency totals separately is a small detail with large consequences for agent answers. An agent that receives one blended number in mixed currencies will repeat it confidently. By giving the model exact, separated figures, the tool makes the correct answer the easy one.

## What agents can do with the CRM

Table: CRM tools available to agents

| Tool | Level | What it does |
| --- | --- | --- |
| `crm.search_contacts` | 0 — read | Finds contacts by name, email or company, optionally by stage |
| `crm.get_contact` | 0 — read | One contact with interaction history, deals and referrals |
| `crm.pipeline_summary` | 0 — read | Deal counts and exact totals per stage and currency, win rate |
| `crm.referral_summary` | 0 — read | Referral totals by direction, status and partner |
| `crm.follow_ups` | 0 — read | Contacts whose follow-up is due within N days, including overdue ones |
| `crm.log_interaction` | 1 — internal write | Adds a note, call, meeting or email summary to a contact's history, marked as written by the agent |
| `crm.set_follow_up` | 1 — internal write | Sets or clears a contact's next follow-up date |
| `drafts.create` | 1 — internal write | Saves an internal draft (email, social post, note or report) for a person to review; nothing is sent |

Three boundaries are deliberate:

- **Agents cannot create, edit or delete contacts and deals.** Those are people's decisions; the tools offer no way to do them.
- **Agents cannot record referrals.** The handler refuses with "Referrals are recorded by people on the Sales page, not by agents." Referrals often involve commitments to partners and, in networking groups, trust between members; the code keeps them human.
- **Level 1 writes are notes, follow-up dates and drafts.** By default they still require approval; an admin can let them run automatically with the organization's *auto-execute Level 1* setting (Chapter 11).

## The Sales Agent at work

The Sales Agent's template instructs it to qualify leads, research prospects and recommend follow-ups. A typical request — "Draft outreach to our warm leads" — exercises the whole CRM toolset.

> **Internal evidence.** On 2026-12-08, as step 2 ("Draft outreach") of the "Hot lead follow-up" workflow (Chapter 12), the Sales Agent on `gemini-3.6-flash` took six model turns: three `crm.search_contacts` calls (narrowing the search), one `crm.get_contact` for the chosen lead, and one `drafts.create`. Because `drafts.create` is a Level 1 action and automatic Level 1 execution is off, even saving the draft became a **pending approval**, showing the draft's kind, title and body for an admin to approve or reject. Nothing was sent, and no contact data was changed. Sending the email would require a further Level 2 action (`gmail.send` or `outlook.send_mail`) with its own approval.

## Imports from HubSpot

Organizations that already use HubSpot can import contacts and deals through the HubSpot integration (Chapter 25). Imported rows carry `external_source = "hubspot"` and the HubSpot id in `external_id`, so a re-import never creates a duplicate. An import adds new records and fills fields that are empty in NEXUS AI, but **never overwrites** a value already there; differences are counted and reported instead. A person can always see where a record came from. The import requires a HubSpot OAuth connection and is therefore classified **Requires external credentials or configuration**; it is covered by integration tests with a fake HubSpot client but has not been run against a real HubSpot account in this project.

## Test evidence

> **Internal evidence.** `tests/integration/test_crm_knowledge.py` contains twelve tests; nine concern the CRM and its agent tools: `test_contacts_crud_and_permissions`, `test_organization_isolation`, `test_interactions_are_append_only`, `test_deals_and_pipeline_totals`, `test_empty_pipeline_has_no_win_rate`, `test_referrals_and_summary`, `test_follow_ups`, and — for the agent side — `test_agent_reads_crm_and_knowledge` and `test_agent_writes_need_approval_and_are_marked`, which checks that Level 1 writes wait for approval and are marked with the agent's name. The CRM screens are covered by web component tests and were exercised in the browser for the screenshots in this book.

Table: CRM and Sales capabilities and their status

| Capability | Status |
| --- | --- |
| Contacts, deals, interactions, referrals with role rules | Implemented and verified |
| Pipeline and referral summaries with exact per-currency totals | Implemented and verified |
| Agent read tools and Level 1 notes / follow-up dates | Implemented and verified (tests and live run) |
| Outreach drafts behind approval | Implemented and verified (live pending approval) |
| HubSpot import | Implemented but not independently verified; requires external credentials |
| Lead scoring model, sequences, email tracking | Not implemented |
| Predictive deal scoring | Proposed future enhancement |

> **Analysis.** NEXUS AI's CRM is intentionally modest compared with Salesforce or HubSpot (Chapter 27): no custom objects, sequences, territories or forecasting. Its value lies elsewhere — in a clean, exact data model that agents can read reliably, and in strict limits on what agents may change. For a small business whose "CRM" today is a spreadsheet and an inbox, that is a reasonable starting point; for one already on HubSpot, the import makes NEXUS AI a layer on top rather than a replacement.
