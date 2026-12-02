# Roadmap

Delivery is phase by phase and task by task. Module `phase` values in
`apps/web/src/config/navigation.ts` refer to this document.

## Phase 1: Foundation

| Task | Scope                                                                                                                                                                                                                    | Status   |
| ---- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | -------- |
| 001  | Monorepo, pnpm/Turbo, Next.js shell + design system, FastAPI foundation, PostgreSQL/pgvector, Redis, Docker Compose, health endpoints, lint/test, docs                                                                   | **Done** |
| 002  | Authentication (argon2id, JWT + rotating refresh sessions), organizations and onboarding, RBAC, PostgreSQL RLS tenant isolation, audit log, members/settings/audit UI                                                    | **Done** |
| —    | Email verification, password reset                                                                                                                                                                                       | Planned  |
| 003  | Claude provider (refusal fallbacks, effort), model catalog, tool framework and action-level policy engine, versioned agent registry with RLS, 10 agent templates, agent studio UI, real test runs, usage records         | **Done** |
| 004  | Agent runtime (policy-checked tool loop, Supervisor delegation, limits, cancellation), durable background worker, tasks/runs/tool-calls/events with RLS, tasks API, AI Command Center, Tasks page, live dashboard counts | **Done** |
| 005  | Approval gateway (payload-hash-bound approvals, expiry, idempotent execution), Level 1 org policy, signed outbound webhooks with SSRF guard, drafts, integrations catalog, Approvals inbox UI                            | **Done** |

## Phase 2: Agent platform

| Scope                                                                                                                  | Status   |
| ---------------------------------------------------------------------------------------------------------------------- | -------- |
| Agent versioning, studio, Supervisor delegation, persistent execution state (Tasks 003–004)                            | **Done** |
| Team management: invitation links, role changes with owner protection, removal and leaving; Roles & Permissions matrix | **Done** |
| Agent Activity page (run statistics per agent) and Usage page (tokens per day/model/source, estimated cost)            | **Done** |
| Workflow foundation (triggers, sequential steps, scheduler)                                                            | Planned  |

## Phase 3: Business intelligence

Sales (including BNI referral workflows), Customer, Marketing, Finance (deterministic figures),
Operations, Executive and Knowledge intelligence.

## Phase 4: Integrations

Google Workspace, Gmail, Calendar, Slack, CRM and accounting integrations, webhooks.

## Phase 5: Enterprise and commercialization

Plans, billing, usage limits, advanced RBAC, SSO, enterprise administration, industry templates,
production hardening.
