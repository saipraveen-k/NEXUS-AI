# API Architecture

Everything a person does in NEXUS AI — and everything an integration or webhook does — goes through one HTTP API. This chapter describes its structure, conventions, access model, error format and documentation. The complete list of endpoints is in Appendix C.

> **Internal evidence.** The API route inventory (`sources/audit/02-api-routes.md`, generated from the code on 2026-12-08) counts **164 routes in 19 route modules** under `apps/api/app/api/v1/routes/`, all mounted at `/api/v1`.

## Structure

Table: Routes per module

| Module | Routes | Area |
| --- | --- | --- |
| `auth` | 18 | Registration, sign-in, two-factor, sessions, email verification, password reset |
| `users` | 1 | The signed-in person's profile |
| `organizations` | 7 | Organizations, members, policy settings, plan usage |
| `team` | 9 | Invitations, roles, activity statistics, usage |
| `agents` | 10 | Agents, versions, templates, industry packs, test runs |
| `ai` | 2 | Model and tool catalog; provider check |
| `tasks` | 11 | Tasks, conversations, timelines, runs, events, cancel, retry |
| `approvals` | 5 | List, counts, detail, approve, reject |
| `workflows` | 11 | Workflows, runs, hook rotation, public event hook |
| `crm` | 17 | Contacts, deals, interactions, referrals, pipeline, follow-ups |
| `knowledge` | 6 | Documents, upload, search |
| `finance` | 22 | Transactions, imports, summary, exchange rates, budgets, invoices, receivables |
| `marketing` | 18 | Campaigns, content lifecycle, results, overview |
| `operations` | 1 | Operations overview |
| `executive` | 5 | Overview, reports |
| `integrations` | 8 | Catalog, webhooks, imports, schedules |
| `connections` | 9 | OAuth connect, callback, disconnect |
| `audit_logs` | 2 | Read and export |
| `health` | 2 | Liveness and readiness |

Each module is thin: it declares the route, its dependencies and its response model, and delegates to a **service** in `app/services/`. Services own business rules and database access; routes never contain SQL. The same services are called by agent tools, so the API and the agents enforce identical rules.

## Access model

Table: Routes by access level (from each route's dependencies)

| Access | Routes |
| --- | --- |
| Any member of the selected organization (viewer and above) | 54 |
| Admin or owner | 40 |
| Member and above | 32 |
| Signed in (no organization needed) | 15 |
| Public (sign-in, registration, health, password reset, the workflow event hook, OAuth callbacks…) | 13 |
| Member of the organization named in the path | 10 |

The organization is selected by the `X-Organization-ID` header. The dependency chain (`api/deps.py`) resolves the session, checks membership (404 if none), enforces the organization's two-factor requirement (403 `two_factor_required`), checks the role (`require_role`), and provides a **tenant database session** for that organization and person. A route cannot obtain a tenant session without passing through these checks.

## Conventions

- **JSON in, JSON out**, with Pydantic models for every request and response; unknown fields in request bodies are rejected (`extra="forbid"`) for most write models.
- **Resource-oriented paths** with nouns (`/contacts/{id}`) and explicit action sub-resources for state changes that are not simple edits (`/approvals/{id}/approve`, `/content/{id}/submit`, `/transactions/{id}/void`, `/tasks/{id}/retry`).
- **Status codes:** 200 for reads and edits, 201 for creation, **202 Accepted** for task submission (work happens later), 204 for deletion.
- **Pagination:** list endpoints with potentially many rows return pages — CRM and finance lists with a `total`, tasks with a `next_cursor`.
- **Money** is always an integer in minor units plus a currency code.
- **Times** are ISO 8601 with time zone; dates are `YYYY-MM-DD`.
- **Request ids:** every response carries `X-Request-ID`, which is also stored in audit entries and logs, so a support conversation can be traced end to end.

## Errors

All errors share one envelope (`core/errors.py`):

```json
{
  "error": {
    "code": "plan_limit_reached",
    "message": "Your plan allows 10 agents. Remove one or ask an operator to change the plan.",
    "request_id": "…",
    "details": null
  }
}
```

The `code` is stable and machine-readable (`two_factor_required`, `provider_not_configured`, `payload_mismatch`, `document_too_large`, `unsupported_document`, `plan_limit_reached`, …); the `message` is written for people. Internal exception details are logged but **never returned** to the client (S-29), and provider errors are mapped to safe messages. Each route declares its possible error statuses (`error_responses(401, 403, 404, 409, 422)`), so they appear in the OpenAPI schema. (The message shown above is illustrative.)

## Rate limits

Redis-backed limits (Chapter 23) apply API-wide (600 requests per minute) and to sensitive operations: sign-in, task creation (60 per hour per organization), agent test runs (30 per hour) and workflow event hooks (30 per minute per hook). A limited request receives 429 with a `Retry-After` header.

## The web proxy

The browser never calls the API directly. The Next.js route `apps/web/src/app/api/v1/[...path]/route.ts` forwards requests to the API with the person's cookies and headers. This keeps the API's address and any server-side secrets out of the browser, makes cookies first-party, and allows the origin check (S-06) to be strict.

## Documentation and types

FastAPI generates an **OpenAPI** schema at `/api/v1/openapi.json` and interactive documentation at `/api/docs` — **only outside production** (`docs_enabled = not settings.is_production`). TypeScript types for the web app are kept in `packages/shared-types` (agents, auth, CRM, executive, finance and other modules), with their own tests.

## Status

Table: API capabilities and their status

| Capability | Status |
| --- | --- |
| 164 routes with role-based access and tenant sessions | Implemented and verified (integration tests across all modules) |
| Uniform error envelope with request ids | Implemented and verified |
| Rate limits | Implemented and verified |
| OpenAPI schema and docs (non-production) | Implemented |
| Public API for third-party developers (API keys, versioning policy, SDK) | Not implemented — the API is designed for the web app; it accepts session cookies or a short-lived bearer access token, but there are no long-lived API keys |
| Outbound event subscriptions (beyond Level 2 webhooks) | Proposed future enhancement |
