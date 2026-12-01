# Security

This document separates controls that are **implemented** from controls that are **planned**.
Do not rely on a planned control.

## Implemented (Task 001)

| Control                          | Where                                                                                                                                                       |
| -------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------- |
| No secrets in frontend code      | Browser calls a same-origin proxy; `API_INTERNAL_URL` is server-only                                                                                        |
| Proxy header allowlist           | `apps/web/src/app/api/v1/[...path]/route.ts` forwards only `accept`, `authorization`, `content-type`, `x-request-id`; rejects `..` and unsafe path segments |
| Security headers                 | `nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy` (`next.config.ts`)                                                              |
| No internals in errors           | Generic 500 envelope; health failures report exception type only. Unit-tested                                                                               |
| Log-injection-safe request IDs   | Caller IDs accepted only if `[A-Za-z0-9._-]{8,128}`. Unit-tested                                                                                            |
| CORS allowlist                   | `CORS_ALLOWED_ORIGINS`; unknown origins get no CORS headers. Unit-tested                                                                                    |
| API docs off in production       | `/api/docs` and OpenAPI return 404 when `ENVIRONMENT=production`. Unit-tested                                                                               |
| Fail-closed configuration        | `DATABASE_URL` / `REDIS_URL` required and scheme-validated                                                                                                  |
| Local ports bound to loopback    | Compose publishes PostgreSQL, Redis, API and web on `127.0.0.1` only                                                                                        |
| Non-root containers              | API and web images run as an unprivileged `nexus` user                                                                                                      |
| Secrets excluded from git/images | `.gitignore` and `.dockerignore` exclude `.env*` (except `.env.example`)                                                                                    |

## Planned (with the task that delivers it)

- **Authentication and JWT validation**, plus **RBAC** (Phase 1)
- **Tenant isolation**: organization-scoped queries **and** PostgreSQL RLS, app connects as a
  non-superuser role (Phase 1)
- **Approval gateway**: Level 0/1/2 action policy; Level 2 needs explicit approval bound to a
  SHA-256 hash of the canonical payload, with expiry and idempotent execution (Phase 1)
- **Audit logs** for every consequential action (Phase 1)
- **Tool allowlists**, execution timeouts and token budgets per agent (Phase 1–2)
- **Prompt-injection defences**: retrieved documents, web pages and emails are untrusted data and
  can never change policies or tool permissions (Phase 1 onward)
- **Encrypted integration credentials** (envelope encryption) and a key-rotation procedure (Phase 4)
- **Rate limiting** backed by Redis (Phase 1–2)
- **Secure uploads**: type sniffing, size limits, isolated storage (Phase 3)
- **Backup and recovery**: managed PostgreSQL PITR and documented restore drills (Phase 5)

## Reporting

Until a security contact is published, report issues privately to the repository owners. Do not
open public issues for vulnerabilities.
