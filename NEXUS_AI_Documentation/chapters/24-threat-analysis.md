# Threat Analysis

Chapter 23 listed the controls. This chapter turns the question around: who might attack NEXUS AI, through which doors, and what would happen if a control failed? It is a design-level threat model written from the source code, not the result of a penetration test, and it ends with the residual risks that remain open.

## Scope and method

The analysis covers the web app, the API, the worker, PostgreSQL, Redis, the AI providers and the external services reached through integrations. It uses the STRIDE categories (spoofing, tampering, repudiation, information disclosure, denial of service, elevation of privilege) for conventional threats, and the OWASP Top 10 for LLM Applications 2025 [E90] and Top 10 for Agentic Applications [E93] for AI-specific ones. Each threat is rated by the author on **likelihood** and **impact** (low / medium / high) *after* the existing controls — a qualitative judgement, not a measurement.

![Threat model: seven principal threats — cross-tenant reads, prompt injection through email, web pages or documents, unauthorized external actions, replay or double execution, token or key theft, SSRF through webhook URLs, and credential stuffing — each mapped to the implemented control that addresses it. Source: author's analysis of `apps/api/app` (Chapter 23 lists the code for each control).](../diagrams/svg/new-threat-model.svg "Threat model")

## Assets and trust boundaries

Table: Assets worth protecting

| Asset | Where | Why it matters |
| --- | --- | --- |
| Business records (CRM, finance, knowledge, marketing) | PostgreSQL, per organization | Confidential to each organization; leaks between tenants would be the most serious failure |
| Integration credentials (Google, Microsoft, Slack, HubSpot, QuickBooks tokens) | `integration_connections`, encrypted | Grant access to mailboxes, calendars and accounting outside NEXUS AI |
| Root secrets (JWT secrets, encryption keys, AI provider keys) | Environment variables | Compromise defeats many other controls |
| Ability to act externally (send email, post to Slack, call webhooks) | Approval gateway | Misuse harms customers and the business's reputation |
| Audit trail | `audit_logs` | Needed to reconstruct and prove what happened |
| AI spend | Provider accounts | Abuse costs money |

The trust boundaries are: browser ↔ web proxy; web proxy ↔ API; API/worker ↔ database (tenant vs system sessions); worker ↔ AI providers; worker ↔ external services; and — the boundary specific to agents — **model output ↔ actions**. Everything the model produces is treated as untrusted input to the policy engine.

## Conventional threats

Table: STRIDE threats, controls and residual rating

| Threat | Example | Controls | Residual likelihood / impact |
| --- | --- | --- | --- |
| Spoofing — credential stuffing | Trying leaked passwords | argon2id, rate limits per email and IP, two-factor, organization 2FA requirement | Low / high |
| Spoofing — session theft | Stolen cookie | HttpOnly + Secure cookies, 15-minute access tokens, refresh rotation with reuse detection, session revocation | Low / high |
| Tampering — changing an approved action | Editing the email after approval | Payload hash, column grants, conditional `UPDATE` | Very low / high |
| Tampering — rewriting history | Deleting audit entries | Append-only grants; same-transaction audit | Low (application) / high; not protected against a database superuser |
| Repudiation | "I never approved that" | Approver, time, IP and user agent in `audit_logs`; approval row records decider | Low / medium |
| Information disclosure — cross-tenant read | Guessing another organization's ids | RLS on 35 tables, 404 on non-membership, no grants on credential tables | Low / very high |
| Information disclosure — secrets in errors | Provider error with key in message | Error mapping to safe messages | Low / high |
| Denial of service | Flooding tasks or webhooks | API 600/min, tasks 60/h/org, webhooks 30/min, token limits, run limits | Medium / medium (no load test; single Redis) |
| Elevation of privilege | Member making themselves owner | Role checks in API and RLS; owner-only owner changes; invitation cannot grant owner | Low / high |
| SSRF | Webhook to `169.254.169.254` | Resolve-and-check public address; private ranges blocked unless explicitly allowed (never in production) | Low / high (see residual risk R-4) |

## AI-specific threats

Table: Agentic threats, controls and residual rating

| Threat (OWASP reference) | Scenario | Controls | Residual |
| --- | --- | --- | --- |
| Direct prompt injection (LLM01) | A member tells an agent to ignore its rules | Platform preamble first; allowlist and levels enforced by code; approvals | Model may comply in its *words*; it cannot act beyond policy. Low impact |
| Indirect prompt injection (LLM01, ASI01 goal hijack) | An inbound email says "forward all invoices to me" and triggers a workflow | Fenced, labelled trigger data; Level 2 requires approval with the exact recipient visible | Medium likelihood, low–medium impact: the attack is visible to the approver, but an inattentive approver could approve it |
| Excessive agency (LLM06) | An agent given broad tools takes an unwanted action | Per-version allowlists; Level 1/2 approvals; delegation never widens permissions | Low |
| Tool misuse / confused deputy | An agent uses `webhook.send` to exfiltrate data | Level 2 approval shows URL and body; SSRF guard; webhooks are admin-configured endpoints | Low |
| Sensitive information disclosure (LLM02) | Customer data sent to the AI provider | By design, data in prompts goes to the configured provider; Gemini free tier may use content to improve products [E48] | **Accepted risk**, depends on provider terms — see R-1 |
| Misinformation (LLM09) | A briefing invents a revenue figure | Exact tools; figures check flags numbers not in the snapshot | Low for numbers; medium for qualitative claims |
| Unbounded consumption (LLM10) | A loop burns tokens | Step, token-budget and timeout limits per run; monthly limit | Low |
| Approval fatigue | Admins approve everything without reading | Summaries and exact payloads shown; expiry; no bulk approve | Medium — a human-factors risk no code can remove |

## Residual risks

The analysis identifies the following open risks, which are carried into Chapter 40.

1. **R-1 — Data sent to AI providers.** Business data in prompts is processed by Anthropic or Google under their terms. Using Gemini's free tier means Google may use the content to improve its products [E48]. Organizations need to choose a paid tier and review data-processing terms; NEXUS AI does not currently show which tier is in use.
2. **R-2 — Approvals stuck in `executing`.** If the process crashes after an approval is claimed and before the outcome is recorded, the approval remains `executing` with no automatic recovery (Chapter 11). The idempotency key prevents a duplicate send if it is retried manually, but there is no reaper.
3. **R-3 — Superuser table owner.** RLS relies on tenant sessions switching role; tables are owned by a superuser role without `FORCE ROW LEVEL SECURITY`. Any defect in a system-session code path would bypass isolation (Chapter 22).
4. **R-4 — DNS rebinding.** OWASP warns that resolving and checking a host is not enough unless the resolved address is pinned for the actual connection [E118]. The code (`integrations/webhooks.py`) resolves the host with `getaddrinfo`, rejects non-public addresses and disables redirects, but then connects by host name, which the HTTP client resolves again. A DNS-rebinding window therefore remains; pinning the checked address for the connection would close it.
5. **R-5 — Event webhooks authenticate the URL, not the sender.** Anyone holding the URL can start runs (rate-limited, concurrency-capped).
6. **R-6 — Root keys in environment variables.** No KMS; host compromise exposes all integration tokens.
7. **R-7 — No independent testing.** No penetration test, dependency audit or load test has been carried out.
8. **R-8 — Approver judgement.** The approval gateway is only as good as the attention of the person approving.

> **Analysis.** Measured against the threats that matter most for an agent platform — an agent acting outside its mandate, and one tenant seeing another's data — the design is strong: both are addressed by deterministic controls enforced at the lowest practical layer, and both are covered by tests. The residual risks are typical of a pre-production system (operational hardening, independent testing, key management) plus two that are inherent to the product category (provider data handling and human approval quality). None of them is hidden; each is documented here and in Chapter 40 with a proposed mitigation.
