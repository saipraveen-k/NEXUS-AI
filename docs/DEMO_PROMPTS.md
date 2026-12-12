# Demo prompt library: Nexus Demo Enterprises

Ready-to-use prompts for the seeded demo organization (see [DEMO_DATA.md](DEMO_DATA.md)). Sign in
as the demo owner, switch to **Nexus Demo Enterprises**, open **Tasks**, choose the agent and
paste the prompt.

Each prompt only asks for what the agent's template tools can do. Agents keep exactly their
template tools; nothing was added for the demo. "Verified" means the prompt was run end to end
against the seeded data on 12 Dec 2026, with the result shown.

| Agent | Prompt | Tools it uses | Verified |
|---|---|---|---|
| Research | "Analyze our business using available CRM, finance and marketing records. Identify opportunities, risks and three recommendations." | crm.\*, finance.summary, marketing.campaign_performance, executive.overview, knowledge.search (web.search is available but not needed) | Not run, to avoid paid web-search calls |
| Sales | "Review our CRM contacts and identify the five most promising follow-up opportunities. Explain your reasoning using actual records." | crm.search_contacts, crm.get_contact, crm.pipeline_summary, crm.follow_ups | A close variant ran: pipeline by stage plus the three deals most likely to close |
| Customer Success | "Identify customers requiring attention and prepare suitable follow-up drafts using available CRM history." | crm.follow_ups, crm.get_contact, drafts.create (needs approval) | Yes: 3 drafts, each waiting for approval |
| Marketing | "Analyze existing campaigns and recommend improvements. Prepare three campaign content ideas." | marketing.list_campaigns, marketing.list_content, marketing.campaign_performance, knowledge.search | Yes |
| Finance | "Review our financial summary, budget status and outstanding receivables. Identify areas requiring attention." | finance.summary, finance.budget_status, finance.receivables, finance.list_transactions | A close variant ran (overdue receivables) |
| Operations | "Review operational health and recent failures. Identify the most important issues and suggest corrective actions." | operations.overview, operations.recent_failures, workspace.list_members | A close variant ran (health check) |
| Executive | "Prepare an executive business overview using available CRM, finance and operational information." | executive.overview, crm.pipeline_summary, finance.\*, operations.overview | Yes |
| Knowledge | "Find the company's services, target customers and pricing information in the knowledge base." | knowledge.search (keyword) | A close variant ran (refund policy question) |
| Compliance | "Review this supplied business policy text and identify potential concerns. Do not claim external verification." Paste the policy text after the prompt. | None: it reviews only the text you supply | Yes |
| Supervisor | "Coordinate the available specialist agents to prepare a business performance report. Delegate only to active agents, collect their findings and produce a consolidated result." | delegate_to_agent, workspace.get_organization | Yes: 5 delegations. The first try hit the old 180 s limit (now 600 s) and one try lost the network |

## More prompts that work well with the seeded data

- **Sales:** "Which BNI referrals are still open, and who referred them?"
- **Sales:** "Which deals in negotiation have an expected close date this month?"
- **Customer Success:** "Which follow-ups are overdue? List contact, company and days overdue."
- **Finance:** "Compare this month's spending with budget by category."
- **Finance:** "How much income came from paid invoices in the last three months?"
- **Marketing:** "Which LinkedIn post in the 'SOPs that scale' series converted best?"
- **Knowledge:** "What is our discount policy, and who can approve more than 10%?"
- **Knowledge:** "What are the payment terms for the Growth package?"
- **Operations:** "Which agent tasks failed recently, and why?"
- **Executive:** "Give me three numbers I should worry about this week."

## What to expect

- **Drafts and approvals:** an agent that creates a draft stops at an approval. Review it under
  **Approvals**. Nothing is sent outside NEXUS from a draft.
- **Knowledge search** is PostgreSQL full-text **keyword** search, not vector or semantic search.
  Use the words a document contains ("refund", "retainer", "GST").
- **Receivables:** `finance.receivables` returns counts and totals only. The Finance Agent
  correctly says it can't name *which* invoices are overdue. The invoice list is in the Finance
  page.
- **Marketing results** are marked "Fictional sample figures for the demo", and agents point
  this out.
- **Cost:** agents use adaptive routing. In the test runs most specialist work went to
  Claude Haiku 5.5. The Supervisor's final synthesis used a larger model.
