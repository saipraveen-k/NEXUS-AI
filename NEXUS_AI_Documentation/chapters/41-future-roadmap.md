# Future Roadmap

This chapter combines two sources: the repository's own roadmap (`docs/architecture/roadmap.md`), whose planned items are classified **Planned**, and the enhancements proposed by this book, classified **Proposed future enhancement**. The two are kept apart so that a reader can tell what the project already intends from what the book recommends. None of the items in this chapter is implemented.

![Roadmap: done — Phases 1–3, Phase 4 except WhatsApp and Xero, Phase 5 in part; immediate — deployment, monitoring, dependency audits, Claude credits; short term — semantic search, structured workflow conditions, notifications; medium term — billing, SSO, KMS, WhatsApp, Xero, two-way sync; long term — organizational memory, agent evaluation, cost-aware routing. Source: `docs/architecture/roadmap.md` and the author's proposals in this chapter.](../diagrams/svg/new-roadmap.svg "Roadmap")

## Where the project stands

> **Internal evidence.** The repository's roadmap has five phases. Phases 1 (foundation), 2 (agent platform) and 3 (business intelligence) are complete apart from semantic search, a saved-reports Research page, bank feeds and social posting. Phase 4 (integrations) is complete except WhatsApp Business, Xero and two-way sync. Phase 5 (enterprise and commercialization) has hardening, plans, enforced two-factor, device management, audit export, industry packs and backups done, and billing, SSO and KMS planned.

## Planned by the project

Table: Planned items from the repository roadmap

| Item | Phase | Dependency noted in the roadmap |
| --- | --- | --- |
| Semantic (vector) search with pgvector | 3 | An embeddings provider |
| Research page with saved reports | 3 | — (research runs today as Research Agent tasks) |
| Bank feeds, Xero | 3–4 | Providers |
| Posting to social networks and email platforms, importing channel analytics | 3–4 | Through the approval gateway |
| WhatsApp Business | 4 | — |
| Two-way CRM and accounting sync | 4 | — |
| Billing with a payment provider, self-service plan changes | 5 | — |
| SSO (SAML/OIDC), advanced RBAC | 5 | — |
| Envelope encryption with a KMS | 5 | — |

## Proposed by this book

The proposals are grouped by horizon. Effort is a rough author's estimate (S: days, M: weeks, L: months) for one experienced developer.

### Immediate — before any customer data

Table: Immediate proposals

| Proposal | Addresses | Effort |
| --- | --- | --- |
| Deploy a staging environment with the proposed architecture; infrastructure-as-code | L-01 | M |
| Production checklist items 1–17 (Chapter 34), including FORCE RLS / non-owner role and a secret manager | R-3, R-6 | M |
| Dependency audits in CI; an external security review; a load test | R-7 | M |
| Paid AI tiers; display of the provider tier; data-processing agreements | R-1 | S |
| Reaper for approvals stuck in `executing` | R-2 | S |
| Pin resolved addresses in the SSRF guard | R-4 | S |
| Fix the small code findings T-01, T-06, T-07, T-08; correct Gemini catalog prices (D-13) | Chapter 40 | S |

### Short term — usefulness and trust

Table: Short-term proposals

| Proposal | Why | Effort |
| --- | --- | --- |
| **Agent evaluation harness** (Chapter 28, Study 1): seeded organization, reference actions, pass^k and cost per correct action | Evidence of agent quality before launch | M |
| **Structured workflow conditions**: a step answers with a declared field (e.g. `verdict: hot / warm / cold`) and conditions test that field | Removes substring fragility (D-12) | S–M |
| **Notifications**: email or Slack messages for pending approvals and critical operations findings | People learn of work waiting for them | S |
| **Edit-and-approve**: an approver edits a pending payload, which creates a new hash approved in the same step | Reduces reject-and-retry friction while keeping payload binding | M |
| **Separation of duties** option for Level 2 actions | Completes the two-person-integrity analogy (T-10) | S |
| **Hybrid knowledge search** with pgvector and rank fusion | Better retrieval (Study 6) | M |
| **Inbound webhook signatures** (optional HMAC) | Authenticates senders (R-5) | S |
| **Metrics, traces and alerts** (OpenTelemetry) | Operability | M |
| **Server-sent events** for timelines | Fewer polling requests | M |
| **Label-aware figures check** | Fewer missed number errors in briefings | S–M |
| **Safe automatic retry** of failed tasks with no Level 1/2 tool calls | Recovers from provider outages | S |

### Medium term — commercial readiness

Table: Medium-term proposals

| Proposal | Why | Effort |
| --- | --- | --- |
| Billing and self-service plans (planned) | Revenue | M |
| Per-organization AI keys (bring your own key) | Cost control, privacy (Chapter 36) | S–M |
| SSO and SCIM (planned) | Larger customers | M |
| KMS envelope encryption (planned) | Key security | M |
| Visual workflow builder with branches | Usability (F-47) | L |
| Sector integrations (e-commerce platform, booking, Xero) | Fit with more industries (Chapter 30) | M each |
| Model Context Protocol support: expose NEXUS AI tools as an MCP server and consume external MCP tools **through the same policy engine and approval gateway** | Ecosystem reach without weakening governance [E75][E76] | M |
| Tamper-evident audit log (hash chain or external shipping) | Evidence against privileged tampering | S–M |
| Generated TypeScript schemas from OpenAPI | Removes schema drift (TD-01) | S |

### Long term — research directions

Table: Long-term proposals

| Proposal | Why |
| --- | --- |
| Organizational memory: curated, reviewable facts that agents can read and propose to update — with updates as Level 1 actions | Agents improve with use, under governance (F-25) |
| Cost-aware model routing: choose the cheapest model that passes an evaluation threshold per task type | Lower cost at equal quality (Chapter 38) |
| Parallel delegation for independent sub-tasks | Faster multi-domain answers (Study 5) |
| Referral-network features: matching and shared referrals between consenting organizations | Chapter 29 |
| Approver-assistance research: highlighting what is unusual about an action | Reduces approval fatigue (Study 2) |
| Customer health scoring with transparent rules | Chapter 15 |

## Principles for the roadmap

> **Analysis.** Three principles from the existing design should constrain every future item. **First, no second execution path:** new capabilities — MCP tools, new integrations, memory updates — must pass the same policy engine and approval gateway as today's tools. **Second, numbers from code, words from models:** new analytics should compute figures deterministically and let models explain them. **Third, honesty in the interface:** planned features stay labelled as planned, and no page shows sample data. Following these principles is what would keep NEXUS AI's distinctive properties intact as it grows.
