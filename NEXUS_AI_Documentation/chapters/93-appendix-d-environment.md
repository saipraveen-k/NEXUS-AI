# Appendix D — Environment Variable Catalog

Configuration is read from environment variables (`apps/api/app/core/config.py`, Pydantic settings). This catalog lists the variable **names** in the repository's `.env.example`, grouped as in that file. Descriptions come from the file's comments or, where it has none, from how `config.py` uses the variable. **No values are reproduced**: neither the example defaults nor the values in the git-ignored `.env`, which this book never read.


## General

Table: Environment variables — General

| Variable | Description |
| --- | --- |
| `ENVIRONMENT` | development \| test \| staging \| production |
| `LOG_LEVEL` | Minimum log level of the API and worker |
| `LOG_JSON` | Emit JSON logs (recommended outside local development) |

## PostgreSQL (pgvector)

Table: Environment variables — PostgreSQL (pgvector)

| Variable | Description |
| --- | --- |
| `POSTGRES_USER` | Database user created by the local PostgreSQL container |
| `POSTGRES_PASSWORD` | Password of that database user (secret) |
| `POSTGRES_DB` | Database name |
| `POSTGRES_PORT` | Host port of the local PostgreSQL container |
| `DATABASE_URL` | SQLAlchemy URL (psycopg 3 driver). Host is `postgres` inside Docker Compose. |

## Redis

Table: Environment variables — Redis

| Variable | Description |
| --- | --- |
| `REDIS_PORT` | Host port of the local Redis container |
| `REDIS_URL` | Redis connection URL (rate limits) |

## API

Table: Environment variables — API

| Variable | Description |
| --- | --- |
| `API_PORT` | Port the API listens on |
| `CORS_ALLOWED_ORIGINS` | Comma-separated list of browser origins allowed to call the API directly |
| `PUBLIC_WEB_URL` | Public base URLs used in links the API generates (invitations, workflow webhooks) |
| `PUBLIC_API_URL` | Public base URL of the API (OAuth callbacks, webhook URLs) |
| `HEALTH_CHECK_TIMEOUT_SECONDS` | Timeout (seconds) for each dependency check in /api/v1/health/ready |

## Web

Table: Environment variables — Web

| Variable | Description |
| --- | --- |
| `WEB_PORT` | Port the web application listens on |
| `API_INTERNAL_URL` | Server-side only: where the Next.js server proxies /api/* requests. Not exposed to the browser. |

## AI providers (server-side only; never exposed to the browser)

Without any key, agents can be configured but not run. Gemini's free tier may use prompts to improve Google's products. Claude is required for the `web.search` and `web.fetch` tools.

Table: Environment variables — AI providers (server-side only; never exposed to the browser)

| Variable | Description |
| --- | --- |
| `GEMINI_API_KEY` | Google Gemini API key (secret; optional; commented out in the template) |
| `GEMINI_BASE_URL` | Override of the Gemini API base URL (optional; commented out) |
| `ANTHROPIC_API_KEY` | Anthropic API key (secret; optional; commented out in the template) |
| `AI_REQUEST_TIMEOUT_SECONDS` | Timeout of one request to an AI provider |
| `AGENT_TEST_RUNS_PER_HOUR` | Limit on Agent Studio test runs per hour |

## Task execution (worker: `pnpm --filter @nexus/api worker`)

Table: Environment variables — Task execution (worker: `pnpm --filter @nexus/api worker`)

| Variable | Description |
| --- | --- |
| `TASKS_PER_HOUR` | Limit on tasks submitted per organization per hour |
| `WORKER_CONCURRENCY` | Number of tasks one worker process runs at the same time |
| `TASK_LEASE_SECONDS` | Lease length after which an abandoned task can be reclaimed by another worker |
| `INBOUND_POLL_INTERVAL_SECONDS` | How often inbox/Slack-triggered workflows check for new messages (30-3600). |

## Authentication

Table: Environment variables — Authentication

| Variable | Description |
| --- | --- |
| `JWT_SECRET` | Signs access tokens. The API refuses values containing "dev-only" in staging/production. |
| `JWT_PREVIOUS_SECRETS` | Rotation: previous secrets (comma-separated) still accepted until their tokens expire. |
| `ACCESS_TOKEN_TTL_SECONDS` | Lifetime of an access token |
| `REFRESH_TOKEN_TTL_SECONDS` | Lifetime of a refresh token |
| `ALLOW_REGISTRATION` | Whether new accounts may register |
| `LOGIN_RATE_LIMIT_ATTEMPTS` | Sign-in attempts allowed per window |
| `LOGIN_RATE_LIMIT_WINDOW_SECONDS` | Length of the sign-in rate-limit window |
| `API_RATE_LIMIT_PER_MINUTE` | Requests per minute per signed-in session (per IP when signed out); 0 disables. |
| `REQUIRE_EMAIL_VERIFICATION` | Accepting an invitation needs a verified email address (needs working email delivery). |
| `EMAIL_VERIFICATION_TTL_HOURS` | Lifetime of an email verification link |
| `PASSWORD_RESET_TTL_MINUTES` | Lifetime of a password reset link |

## Email (SMTP)

Table: Environment variables — Email (SMTP)

| Variable | Description |
| --- | --- |
| `SMTP_HOST` | Verification, password reset and security notices. Without SMTP_HOST and EMAIL_FROM, development writes each email (with its link) to the API log; staging and production send nothing and the UI says email delivery isn't configured. |
| `SMTP_PORT` | SMTP server port |
| `SMTP_USERNAME` | SMTP user name |
| `SMTP_PASSWORD` | SMTP password (secret) |
| `SMTP_SECURITY` | starttls (587), ssl (465), or none (development only) |
| `EMAIL_FROM` | Sender address of system email |

## Security (later tasks)

Table: Environment variables — Security (later tasks)

| Variable | Description |
| --- | --- |
| `CREDENTIALS_ENCRYPTION_KEY` | Fernet key for stored credentials (webhook secrets, integration tokens). This example key is rejected in staging/production. |
| `ALLOW_PRIVATE_WEBHOOK_TARGETS` | Local development only: allow webhooks to localhost / private networks. |

## OAuth integrations (optional)

Table: Environment variables — OAuth integrations (optional)

| Variable | Description |
| --- | --- |
| `GOOGLE_OAUTH_CLIENT_ID` | Google OAuth client id. Each provider needs a registered OAuth app with the redirect URI `{PUBLIC_API_URL}/api/v1/integrations/oauth/<provider>/callback`; left empty, the integration shows "Not configured" |
| `GOOGLE_OAUTH_CLIENT_SECRET` | Google OAuth client secret (secret) |
| `MICROSOFT_OAUTH_CLIENT_ID` | Microsoft Entra application (client) id |
| `MICROSOFT_OAUTH_CLIENT_SECRET` | Microsoft Entra client secret (secret) |
| `SLACK_CLIENT_ID` | Slack app client id |
| `SLACK_CLIENT_SECRET` | Slack app client secret (secret) |
| `HUBSPOT_CLIENT_ID` | HubSpot app client id |
| `HUBSPOT_CLIENT_SECRET` | HubSpot app client secret (secret) |
| `QUICKBOOKS_CLIENT_ID` | Intuit (QuickBooks) app client id |
| `QUICKBOOKS_CLIENT_SECRET` | Intuit app client secret (secret) |
| `QUICKBOOKS_ENVIRONMENT` | sandbox (development companies) or production |

> **Analysis.** Secrets in this list (signing keys, the credentials-encryption key, AI provider keys, OAuth client secrets, database and SMTP passwords) are read from the process environment. Chapter 34 recommends a secret manager or KMS before production (R-6).
