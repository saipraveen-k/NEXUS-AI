# Production Deployment

**NEXUS AI has not been deployed to production.** It runs on a developer's machine with Docker Compose, and there is no staging environment, no infrastructure-as-code and no production configuration. This chapter therefore describes three things: what the repository already provides for deployment, a **proposed** production architecture, and the checklist of work required before real customer data could be handled.

## What exists today

Table: Deployment assets in the repository

| Asset | What it provides |
| --- | --- |
| `apps/api/Dockerfile` | Multi-stage build with uv on `python:3.12-slim`; runs as a non-root user `nexus`; a `HEALTHCHECK` calling `/api/v1/health`; Uvicorn with `--proxy-headers` |
| `apps/web/Dockerfile` | Multi-stage build on `node:22-alpine`; Next.js standalone server; non-root user |
| `docker-compose.yml` | PostgreSQL 17 with pgvector, Redis 8, Mailpit; API and web under the `app` profile |
| Environment validation (`core/config.py`) | In `staging` and `production`, start-up **fails** if `JWT_SECRET` or `CREDENTIALS_ENCRYPTION_KEY` is a development placeholder, if SMTP is unencrypted, or if private webhook targets are allowed; OpenAPI docs are disabled in production; cookies are `Secure` and HSTS is sent outside development |
| Health endpoints | Liveness and readiness (PostgreSQL, pgvector, Redis) with safe error messages |
| Backups | `scripts/backup.sh`, `restore.sh`, `backup-drill.sh` and an operations guide |
| CI | Lint, type checks, tests and builds on every push and pull request |
| Operator CLI | `python -m app.cli` — set plans, rotate credentials, and other operator tasks |

These are good foundations: the containers follow common hardening practice (non-root users, health checks, slim images), and the configuration refuses to start in production with insecure defaults — a protection many projects lack.

## Proposed production architecture

![Proposed production architecture (not deployed): browsers reach the web app over HTTPS (proposed host: Vercel); the web app proxies `/api/v1` to API containers on a managed container service; API and worker containers use managed PostgreSQL 17 with pgvector and point-in-time recovery, and managed Redis; workers scale horizontally thanks to `SKIP LOCKED`; secrets come from a secret manager or KMS (planned); logs, metrics and alerts are not implemented. Source: `infrastructure/README.md` (target hosting) and the author's analysis.](../diagrams/svg/new-proposed-deployment.svg "Proposed production deployment")

`infrastructure/README.md` names the intended targets: **Vercel** for the web app, **container hosting** for the API and workers, **managed PostgreSQL** and **managed Redis**; object storage only if original uploads are ever kept (today only extracted text is stored). The architecture suits that plan:

- **Stateless API containers** can be scaled behind a load balancer; sessions live in the database and rate-limit counters in Redis.
- **Workers scale horizontally** without coordination, because work is claimed with `FOR UPDATE SKIP LOCKED` and protected by leases (Chapter 10).
- **One database** holds all state, so backups, point-in-time recovery and encryption at rest are handled by the managed provider.
- **Outbound traffic** goes only to the AI providers and the configured integrations, which simplifies egress rules.

> **Analysis.** A single-region deployment with managed PostgreSQL and two or more API and worker containers would be a reasonable first production shape for small-business customers. Multi-region operation is not needed initially and would require rethinking the database-as-queue design.

## Before going to production

The repository's own checklist (`CHECKLIST.md`, section 5) lists the steps that need an operator's accounts, secrets or infrastructure and are therefore **not done**. This book agrees with the list and adds the items marked *(book)*.

Table: Production readiness checklist

| # | Item | Status |
| --- | --- | --- |
| 1 | `ENVIRONMENT=production`; new `JWT_SECRET` and `CREDENTIALS_ENCRYPTION_KEY` | Not done |
| 2 | AI keys on API and worker; **paid Gemini tier** for real customer data | Not done (development uses the free tier) |
| 3 | SMTP configured so verification and reset emails are delivered | Not done (Mailpit locally) |
| 4 | Public URLs and CORS origins set to real domains behind HTTPS | Not done |
| 5 | OAuth apps registered (Google, Microsoft, Slack, HubSpot, Intuit) | Not done |
| 6 | Managed PostgreSQL 17 + pgvector and managed Redis; connect as a **non-superuser owner role** | Not done |
| 7 | At least one worker process; scaling policy | Not done |
| 8 | Scheduled backups copied off the host; periodic restore drills | Scripts exist; schedule not done |
| 9 | Point-in-time recovery at the database provider | Not done |
| 10 | Dependency audits and a security review of the deployed system | Not done |
| 11 | *(book)* `FORCE ROW LEVEL SECURITY` or non-owner application role (Chapter 22) | Not done |
| 12 | *(book)* Secret manager or KMS for root keys | Not done |
| 13 | *(book)* Central logs, metrics, alerting and uptime monitoring (Chapter 35) | Not done |
| 14 | *(book)* Reaper for approvals stuck in `executing` (Chapter 11) | Not done |
| 15 | *(book)* Pin resolved addresses in the SSRF guard (Chapter 24) | Not done |
| 16 | *(book)* Load test of API, worker and database | Not done |
| 17 | *(book)* Privacy policy, terms, data-processing agreements with AI providers | Not done |

## Environment configuration

All settings are environment variables, documented by name in `.env.example` and listed in Appendix D (names and descriptions only). They fall into groups: environment and URLs; database and Redis; authentication secrets and token lifetimes; credential encryption keys; AI providers (Anthropic and Gemini keys, base URLs, default models); worker concurrency and leases; rate limits; SMTP and email; OAuth client ids and secrets per integration; webhook and inbound polling settings. Secrets must be provided by the hosting platform's secret store, never committed.

## Status

Table: Deployment status

| Aspect | Status |
| --- | --- |
| Container images with non-root users and health checks | Implemented |
| Production configuration guards | Implemented and verified (unit test `test_production_rejects_dev_key_and_private_targets`) |
| Backup and restore scripts with drill | Implemented and verified (drill 2026-12-08) |
| Any deployed environment (staging or production) | **Not implemented** |
| Infrastructure-as-code | Not implemented |
| Proposed architecture | Proposed future enhancement |
