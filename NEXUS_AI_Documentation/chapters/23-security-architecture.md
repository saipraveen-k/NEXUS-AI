# Security Architecture

This chapter describes the security controls built into NEXUS AI: how people authenticate, how sessions are protected, how authorization and tenant isolation work, how secrets and credentials are stored, and how the platform defends against the risks that are specific to AI agents. Each control is listed with the code that implements it and the tests that exercise it.

> **Internal evidence.** The controls below come from a code audit carried out on 2026-12-08 (`sources/audit/06-security-controls.md`), checked against the source. This is **a code audit, not a penetration test**. No security certification, third-party assessment, dependency-vulnerability audit or load test has been done. The platform must not be described as production-ready on the strength of this chapter.

## Authentication

![Sign-in with two-factor authentication: the person submits email and password; rate limits apply per email and per IP; the password is verified with argon2id (equal time for unknown emails); if two-factor is enabled the API returns a short-lived challenge instead of a session; a valid TOTP code or unused recovery code completes sign-in; a session, a short-lived access token and a rotating refresh token are issued as HttpOnly cookies; every step is audited. Source: `docs/architecture/flows.md` ("Sign-in with two-factor"), rendered unchanged.](../diagrams/svg/repo-flows-sign-in-with-two-factor.svg "Sign-in with two-factor")

Table: Authentication controls

| # | Control | Implementation | Tests |
| --- | --- | --- | --- |
| S-01 | Password hashing | argon2id (`core/security.py`); rehash when parameters change; `burn_password_check` spends the same time on unknown emails, so response time does not reveal which emails have accounts | `unit/test_security.py` |
| S-02 | Password policy | `validate_password_policy` | `unit/test_security.py` |
| S-03 | Access tokens | Short-lived JWTs (default 900 s) with issuer and key id; previous signing secrets accepted during rotation | `test_jwt_secret_rotation_keeps_current_sessions_until_removed` |
| S-04 | Refresh tokens | Random, stored only as hashes, **rotated on every use**; reuse of a rotated-out token revokes the whole session and is audited (`auth.refresh_token_reuse_detected`) | `test_refresh_rotates_and_detects_reuse` |
| S-05 | Cookies | HttpOnly; `Secure` outside development and test | `test_secure_cookie_default_by_environment` |
| S-09 | Email links | Single-use, hashed, expiring tokens for email verification (48 h) and password reset | `test_expired_link_is_refused` |
| S-10 | Two-factor | RFC 6238 TOTP [E121] with authenticator apps, hashed recovery codes, and an organization-level requirement | `test_mfa.py`, `unit/test_totp.py` |

![The sign-in page of the local development build, with email and password and a link to reset a forgotten password; a two-factor step follows for accounts that enabled it. Captured on 2026-12-08 (dark theme).](../assets/screenshots/23-4-sign-in.png "Sign-in page")

> **Analysis.** argon2id is the algorithm OWASP recommends first for password storage [E119]; refresh-token rotation with reuse detection follows the OAuth security best current practice [E120]. Every authentication event — sign-in, failure, two-factor challenge, password change, session revocation — is written to the audit log, giving administrators the trail that incident response needs.

## Web and API protections

Table: Request-level controls

| # | Control | Implementation |
| --- | --- | --- |
| S-06 | Cross-site request protection | `OriginCheckMiddleware` rejects cookie-authenticated writes from untrusted origins |
| S-07 | Security headers | `nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, COOP, `Permissions-Policy`, CSP `default-src 'none'` on the API, `Cache-Control: no-store`; HSTS outside development |
| S-08 | Rate limits (Redis) | Sign-in 10 per 15 minutes per email (per-IP limit three times higher); API-wide 600 per minute; tasks 60 per hour per organization; agent test runs 30 per hour; workflow webhooks 30 per minute |
| S-26 | Secrets stay server-side | No `NEXT_PUBLIC_` variables; the web app proxies `/api/v1` through a Next.js route, so the browser never talks to the API or providers directly |
| S-29 | Error hygiene | Provider and readiness errors are mapped to safe messages without upstream details or secrets |

> **Internal evidence.** During the audit the sign-in rate limit was triggered live and returned HTTP 429, confirming that the limiter is active in the development environment.

## Authorization and tenant isolation

| # | Control | Implementation |
| --- | --- | --- |
| S-11 | Role checks | `require_role` dependencies (owner > admin > member > viewer) on 72 routes, plus in-handler checks for organization settings and team changes |
| S-12 | Row-level security | Tenant sessions under `nexus_app` with `app.user_id`/`app.org_id`; 112 policies on 35 tables; cross-tenant reads return 404 (16 tests in `test_tenancy.py`) |
| S-13 | Credential tables | `auth_sessions`, `auth_refresh_tokens`, `user_tokens`, `user_mfa`: no grants at all to the application role |
| S-14 | System sessions | RLS-bypassing sessions only for authentication, invitation acceptance, webhook token lookup, worker jobs spanning organizations, loading a task before running it as its creator, and the CLI |
| S-15 | Append-only audit log | The application role can only read and insert |

Chapter 22 explains the mechanism in detail. The important property is **defence in depth**: a request must pass the API's role check *and* the database's policy, and the two are defined from the same role ranking.

## Secrets and credentials

| # | Control | Implementation |
| --- | --- | --- |
| S-19 | Credential encryption | Integration tokens encrypted with MultiFernet (`core/crypto.py`): a current key plus old keys for rotation; `rotate-credentials` CLI re-encrypts; the development key is refused outside development |
| S-20 | OAuth | Single-use `state` bound to the admin and organization (10 minutes), PKCE [E122] for Google and Microsoft, encrypted tokens, revocation on disconnect |
| S-21 | Outbound webhook signing | HMAC-SHA256 over timestamp and body, 300-second tolerance; secrets rotatable |
| S-23 | Inbound workflow webhooks | 256-bit secret URL, only its SHA-256 stored, shown once, rotatable; JSON ≤ 16 KB; rate-limited |

Environment variables hold the root secrets (JWT signing secrets, the credential-encryption keys, provider API keys). The `.env` file is git-ignored; `.env.example` lists the variable names with comments and no values (Appendix D). There is no KMS or envelope encryption: the keys are only as safe as the environment of the processes that read them.

## AI-specific controls

These controls address the risks that the OWASP Top 10 for LLM Applications [E90] and the OWASP Top 10 for Agentic Applications [E93] describe — above all prompt injection (LLM01) and excessive agency (LLM06 [E91]).

Table: Controls against AI-specific risks

| # | Control | What it prevents | Where |
| --- | --- | --- | --- |
| S-16 | Action policy | An agent using a tool it was not given, or acting without approval | `tools/policy.py` — the model cannot change the decision |
| S-17 | Payload-bound approvals | An action different from the one a person reviewed being executed | `services/approvals.py`; payload column not updatable in the database |
| S-18 | Idempotent execution | An approved action running twice | `ToolContext.idempotency_key` passed to each provider |
| S-22 | SSRF guard | An agent or admin pointing a webhook at internal addresses (cloud metadata, localhost, private ranges) | `validate_url_syntax`, `ensure_public_target` |
| S-24 | Prompt-injection boundary | Instructions hidden in documents, emails, webhooks or tool output being obeyed | Platform rules first; untrusted content fenced and labelled as data (`ai/prompts.py`, `runtime/workflows.py`, `runtime/inbound.py`, `tools/business.py`) |
| S-25 | Upload validation | Malicious or oversized files | Extension allowlist, strict UTF-8, 2 MB streaming limit, DOCX entity/DTD refusal (XXE), PDF page and character caps, encrypted PDFs refused |
| S-27 | Deterministic money and figures check | Invented or altered numbers | Integer minor units, exact rounding, `unverified_numbers` |
| S-28 | Spend limits | Runaway token consumption | Monthly token limit; per-run token budget, steps and timeout |

[[fig:new-security-layers]] in Chapter 4 shows how these controls stack: every request passes the proxy, middleware, authentication, membership, role and row-level-security layers, and every agent action additionally passes the allowlist, the action policy, the approval gateway and idempotent execution.

> **Analysis.** The research on prompt injection is clear that labelling untrusted input reduces but does not eliminate the risk; spotlighting reduced attack success from over 50 % to under 2 % in one study [E98], and designs such as CaMeL that separate control flow from data offer provable guarantees at some cost in capability [E99]. NEXUS AI's position is pragmatic: it labels untrusted content (reduction) and puts a deterministic, human-held gate in front of every consequential action (containment). The containment is what matters most: even a fully hijacked agent can at worst *request* an email, and a person sees the exact email before it can be sent.

## What is not done

The repository's own checklist and roadmap list the following as not done, and this book agrees:

- dependency-vulnerability audits (`pnpm audit`, `pip-audit`) as a routine step, load testing and penetration testing;
- KMS envelope encryption for root keys;
- single sign-on (SAML/OIDC) and SCIM;
- a third-party security review of a deployed system;
- tamper-evidence of the audit log against a database administrator;
- malware scanning of uploaded documents.

## Status

Table: Security capabilities and their status

| Area | Status |
| --- | --- |
| Authentication, sessions, two-factor, email links | Implemented and verified (unit and integration tests) |
| Request protections and rate limits | Implemented and verified (tests; rate limit observed live) |
| Authorization and RLS tenant isolation | Implemented and verified (16 tenancy tests, live database) |
| Credential encryption, OAuth with PKCE, webhook signing | Implemented and verified (tests); OAuth flows not exercised against real providers |
| AI-specific controls (policy, approvals, idempotency, SSRF, injection boundary) | Implemented and verified (tests and live approval) |
| Penetration test, dependency audit, SSO, KMS | Not implemented / not done |
