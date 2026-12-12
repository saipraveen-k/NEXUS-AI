# Demo data: Nexus Demo Enterprises

A repeatable, fictional demo organization whose business modules hold connected data that the
built-in agents can read through their existing tools. All people, companies and figures are
invented. Emails use the reserved `.example` domain, so nothing can reach a real inbox.

| | |
|---|---|
| Organization | **Nexus Demo Enterprises** (slug `nexus-demo-enterprises`) |
| Profile | Professional Services and Business Consulting, SMB, INR, Asia/Kolkata, active (stored in `organizations.settings.demo_seed`, since there are no columns for these) |
| Owner | The existing `DEV_DEMO_EMAIL` user. No accounts or passwords are created |
| Seed code | `apps/api/app/scripts/seed_demo_data.py`, with data in `demo_data.py` and `demo_documents.py` |
| Validation | `apps/api/app/scripts/validate_demo_data.py` |
| Prompts | [DEMO_PROMPTS.md](DEMO_PROMPTS.md) |

## Commands

Run from `apps/api`, with the environment from the root `.env` loaded:

```powershell
uv run python -m app.scripts.seed_demo_data --dry-run      # show what would be created
uv run python -m app.scripts.seed_demo_data                # create, or top up, the demo org
uv run python -m app.scripts.validate_demo_data            # check data through the agents' read-only tools
uv run python -m app.scripts.seed_demo_data --reset-demo --confirm nexus-demo-enterprises
```

Options: `--owner-email` (default `DEV_DEMO_EMAIL`) and `--organization-id` (target a specific
demo organization).

## Safety

- **Services, not SQL.** Every record is created by the same service functions the API uses
  (`crm`, `finance`, `marketing`, `knowledge`, `workflows`, `team`, `agents.service`). Validation,
  plan limits and audit logging all apply.
- **RLS stays on.** Writes run in `tenant_session` as the demo owner, scoped to the demo
  organization. A system session is used only to look up the owner and the organization.
- **Demo-only.** The script refuses any organization that lacks the `demo_seed` marker, including
  one passed with `--organization-id`. Example: the Bean Street org was refused with exit code 2.
- **Idempotent.** Each record is looked up by a stable key first: contact email, deal title,
  invoice number, campaign name, content title, document title, transaction date and description,
  budget category and month, and workflow name. Contacts also carry
  `external_source = "nexus-demo"` and `external_id`. A second run creates nothing.
- **Reset** deletes only the marked demo organization, and its records cascade. It needs
  `--confirm nexus-demo-enterprises`, and `--dry-run` previews it. Under RLS only the owner can
  delete an organization.
- **Nothing goes out.** Workflows are manual, no agent runs during seeding, and team members are
  pending invitations to `@nexus-demo.example` addresses. NEXUS creates a single-use link and
  doesn't email it.

## Module mapping

| Module | Tables | Seeded | Notes |
|---|---|---|---|
| CRM contacts | `contacts` | 30 contacts at 15 companies | Stages: 8 customer, 8 prospect, 6 lead, 2 former customer, 6 partner. Sources: BNI referral, Website inquiry, LinkedIn, Direct inquiry, Event networking, Partner referral. There is no companies table; `company` is a field on the contact |
| Follow-ups | `contacts.next_follow_up_on` | 15 | No separate table. 5 are overdue, 1 is due today and the rest are upcoming |
| Deals | `deals` | 20 | 4 new, 5 qualified, 3 proposal, 3 negotiation, 3 won, 2 lost (with lost reason). There is no "contacted" stage; the prospect contact stage covers it |
| Interactions | `interactions` | 42 | 32 calls, meetings, emails and notes, plus 10 referral entries the service adds automatically. All dated in the past |
| Referrals | `referrals` | 10 | 7 received and 3 given; open, contacted, converted and closed_lost; BNI Aurora chapter |
| Transactions | `finance_transactions` | 30 manual, plus 4 from paid invoices | Six months of rent, software and a retainer, plus one-off income and expenses. No future dates |
| Budgets | `finance_budgets` | 30 | 5 categories (Rent, Software, Marketing, Travel, Professional fees) × 6 months |
| Invoices (receivables) | `finance_invoices` | 10 | 4 paid, 5 sent (3 overdue: ₹2,85,560) and 1 draft. 18% GST. Payments were recorded with `mark_paid`, so revenue equals the ledger |
| Campaigns | `marketing_campaigns` | 5 | Email, referral, social, product launch and retention. Campaign type and audience are written into `objective`, since there are no columns for them |
| Content | `marketing_content` | 15 | idea, draft, in_review, approved and published. Each went through the real review flow (content-hash approval) |
| Performance | `marketing_results` | 7 | Only for published content. Source is labelled "Fictional sample figures for the demo" |
| Knowledge | `knowledge_documents`, `knowledge_chunks` | 10 | Company profile, services, pricing, target customers, sales policies, support guidelines, marketing strategy, refund and cancellation, FAQ, operating procedures |
| Agents | `agents`, `agent_versions` | 10 | One per template, with template tools fitted to configured providers (never widened). The Supervisor has a second version with a 600 s time limit (was 180 s) so it can wait for its specialists |
| Workflows | `workflows` | 2 | Manual only: "Weekly receivables review" and "Monday pipeline and follow-ups" |
| Team | `invitations` | 3 | Pending admin, member and viewer invitations. The free plan allows 5 members |
| Operations | `tasks`, `agent_runs`, `tool_calls`, `approvals`, `drafts`, `workflow_runs` | From real runs | There is no separate operations table. The Operations Agent measures real tasks, approvals and workflow runs, so this data comes from actually using the agents |

## Validation results (12 Dec 2026)

- `validate_demo_data`: **32 passed, 0 failed**. It covers:
  - 18 read-only tool calls across workspace, CRM, finance, marketing, knowledge, operations and executive;
  - 4 invoice-to-ledger checks;
  - 10 agent tool-allowlist checks.
- A rerun of the seeder created 0 records and found all of them already there.
- Live agent tasks (real model calls via the worker): Finance, Knowledge, Sales, Operations,
  Customer Success, Marketing, Executive, Compliance and Supervisor all **succeeded**. The
  Supervisor delegated 5 times.
  - Two earlier Supervisor attempts **failed**: one at the old 180 s limit, one when the network
    to the AI provider dropped. Both now appear in operations data as real failures.
  - The Research Agent was **not run**.
- Approvals: the Customer Success Agent's 3 `drafts.create` calls stopped at
  `approval_required`. They are pending, and nothing was executed or sent.

## Known limitations

- `finance.receivables` returns totals only, so agents can't name individual overdue invoices.
  The Finance page lists them.
- Knowledge search is keyword (PostgreSQL full-text), not vector search.
- The org profile fields (industry, currency, timezone, type) live in `settings.demo_seed`, not in
  dedicated columns.
- There are no companies or follow-up tables (see the mapping above).
