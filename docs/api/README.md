# API reference

Base path: **`/api/v1`**. Outside production, the interactive OpenAPI UI is at `/api/docs`.

## Conventions

- JSON request and response bodies; Pydantic validates both directions.
- Every error uses one envelope:

```json
{ "error": { "code": "not_found", "message": "Not Found", "request_id": "…", "details": null } }
```

- `X-Request-ID` is echoed on every response. Include it when reporting problems.
- **Authentication:** the `nexus_access` httpOnly cookie (browsers) or `Authorization: Bearer <jwt>`.
- **CSRF:** cookie-authenticated `POST/PATCH/PUT/DELETE` requests must send an allowlisted `Origin`.
- **Organization context:** organization-scoped endpoints take the organization from the path, or
  from the `X-Organization-ID` header. Non-members get **404**.
- Pagination is keyset-based: responses include `next_cursor`; pass it back as `?cursor=`.

| Status | `error.code` examples                                   | Meaning                                                     |
| ------ | ------------------------------------------------------- | ----------------------------------------------------------- |
| 401    | `unauthorized`                                          | Missing, invalid or expired session                         |
| 403    | `forbidden`, `origin_rejected`, `registration_disabled` | Authenticated but not allowed                               |
| 404    | `not_found`                                             | Missing, or belongs to another organization                 |
| 409    | `conflict`                                              | Duplicate email or slug                                     |
| 422    | `validation_error`                                      | `details` lists `{loc, msg, type}` per field                |
| 429    | `rate_limited`                                          | See `Retry-After`                                           |
| 503    | `service_unavailable`                                   | Dependency down (authentication fails closed without Redis) |

## Health

| Method & path       | Description                                                                                             |
| ------------------- | ------------------------------------------------------------------------------------------------------- |
| `GET /health`       | Liveness. No dependency calls.                                                                          |
| `GET /health/ready` | PostgreSQL, `vector` extension, Redis. **200** when all are `ok`, otherwise **503** with the same body. |

## Authentication

| Method & path                    | Body                                      | Result                                                                                                               |
| -------------------------------- | ----------------------------------------- | -------------------------------------------------------------------------------------------------------------------- |
| `POST /auth/register`            | `{email, password, full_name}`            | **201** `{user}` and sets cookies. 409 if the email exists.                                                          |
| `POST /auth/login`               | `{email, password}`                       | **200** `{user}` and sets cookies. 401 with a generic message. 429 when rate limited.                                |
| `POST /auth/refresh`             | none (uses `nexus_refresh` cookie)        | **200** `{user}`, rotated cookies. Reusing an old token → 401 and the session is revoked.                            |
| `POST /auth/logout`              | none                                      | **204**. Revokes the session and clears cookies.                                                                     |
| `GET /auth/options`              | none                                      | `{registration_open, email_delivery: smtp                                                                            | log | off, email_verification_required}` |
| `POST /auth/verify-email`        | `{token}`                                 | **204**. Marks the address verified. **400** `invalid_link` if used, superseded or expired (48 h). Works signed out. |
| `POST /auth/verify-email/resend` | signed in                                 | `{sent}`: whether the email was handed to SMTP. Supersedes earlier links. **409** if already verified; 5/hour.       |
| `POST /auth/password/forgot`     | `{email}`                                 | **202** whether or not the account exists; the email is sent after the response. 3/hour per address, 10/hour per IP. |
| `POST /auth/password/reset`      | `{token, password}`                       | **204**. New password, email marked verified, **every session signed out**, notice email. Link: single use, 60 min.  |
| `POST /auth/password/change`     | signed in, `{current_password, password}` | `{other_sessions_signed_out}`; this device stays signed in. **400** `wrong_password`. Notice email.                  |

Tokens are **never** returned in response bodies. `/users/me` includes `email_verified`. With
`REQUIRE_EMAIL_VERIFICATION=true`, accepting an invitation needs a verified address (**403**
`email_unverified`).

## Users

| Method & path   | Result                                                                                      |
| --------------- | ------------------------------------------------------------------------------------------- |
| `GET /users/me` | `{id, email, full_name, created_at, memberships: [{organization: {id, name, slug}, role}]}` |

## Organizations

| Method & path                         | Role               | Result                                                                                                     |
| ------------------------------------- | ------------------ | ---------------------------------------------------------------------------------------------------------- |
| `POST /organizations` `{name, slug?}` | any signed-in user | **201**. The caller becomes `owner`. The slug is derived from the name if omitted, with a suffix if taken. |
| `GET /organizations`                  | —                  | Organizations the caller belongs to, with their role                                                       |
| `GET /organizations/{id}`             | viewer+            | Organization with the caller's role                                                                        |
| `PATCH /organizations/{id}` `{name}`  | admin+             | Renamed organization. Audited as `organization.updated`.                                                   |
| `GET /organizations/{id}/members`     | viewer+            | `[{user_id, email, full_name, role, joined_at}]`                                                           |

## Audit logs

| Method & path                                  | Role   | Result                                                                                                              |
| ---------------------------------------------- | ------ | ------------------------------------------------------------------------------------------------------------------- |
| `GET /audit-logs?limit=1..100&cursor=&action=` | admin+ | `{items, next_cursor}`, newest first. Needs `X-Organization-ID`. `action` filters by prefix (e.g. `organization.`). |

## AI catalog

| Method & path             | Role      | Result                                                                                                          |
| ------------------------- | --------- | --------------------------------------------------------------------------------------------------------------- |
| `GET /ai/catalog`         | signed in | `{provider, models, tools, templates}`. `provider` reports `configured`, `reachable` (last check) and `detail`. |
| `POST /ai/provider/check` | admin+    | Verifies the Claude key via the Models API (spends no tokens). Cached for 5 minutes.                            |

## Agents

All agent endpoints are organization-scoped with `X-Organization-ID`. Members can read; admins and
owners can change configuration and run tests.

| Method & path                                                     | Role    | Result                                                                                                                                                                                                                                                       |
| ----------------------------------------------------------------- | ------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `GET /agents`                                                     | viewer+ | Agents with their current model, effort and tool count                                                                                                                                                                                                       |
| `POST /agents` `{name, description?, icon?, agent_type?, config}` | admin+  | **201**. Creates the agent and version 1. 409 if the name exists.                                                                                                                                                                                            |
| `POST /agents/from-template` `{agent_type, name?}`                | admin+  | **201**. Copies a built-in template into an editable agent.                                                                                                                                                                                                  |
| `GET /agents/{id}`                                                | viewer+ | Agent and its current configuration                                                                                                                                                                                                                          |
| `PATCH /agents/{id}` `{name?, description?, icon?, status?}`      | admin+  | Metadata and enable/disable. Audited.                                                                                                                                                                                                                        |
| `GET /agents/{id}/versions`                                       | viewer+ | All versions, newest first                                                                                                                                                                                                                                   |
| `POST /agents/{id}/versions` `{config, change_note?}`             | admin+  | **201**. New immutable version; becomes current.                                                                                                                                                                                                             |
| `POST /agents/{id}/test` `{input}`                                | admin+  | One real Claude call with the current version, no tools. Returns output, stop reason, model used (fallback aware), token usage, estimated cost and latency. **503** `provider_not_configured` without a key; **429** past the hourly per-organization limit. |

`config` is `{instructions, model_id, effort, temperature, tools, limits}`. It is validated against
the model catalog (`effort` must be supported, `temperature` only where the model accepts it) and
the tool registry (unknown tools are rejected). `limits` is
`{max_steps, timeout_seconds, max_output_tokens, token_budget}`.

## Tasks and runs

Organization-scoped with `X-Organization-ID`. Viewers read; members submit, cancel their own
tasks (admins: any) and retry.

| Method & path                                        | Result                                                                                                                                                                                                                                   |
| ---------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `POST /tasks` `{input, agent_id?, follow_up_of?}`    | **202** queued task. Defaults to the active Supervisor; `follow_up_of` continues a conversation with its history. **503** without a Claude key, **409** `no_agent` without a Supervisor, **429** past the hourly per-organization limit. |
| `GET /tasks?status=&conversation_id=&limit=&cursor=` | Tasks, newest first (keyset pagination)                                                                                                                                                                                                  |
| `GET /tasks/stats`                                   | Counts by status                                                                                                                                                                                                                         |
| `GET /tasks/conversations`                           | Recent conversations (a task and its follow-ups)                                                                                                                                                                                         |
| `GET /tasks/{id}`                                    | Task with its agent runs (delegated runs carry `parent_run_id` and `depth`)                                                                                                                                                              |
| `GET /tasks/{id}/timeline?after_seq=`                | Ordered execution events; poll with `after_seq`                                                                                                                                                                                          |
| `POST /tasks/{id}/cancel`                            | Queued → cancelled at once; running → stops before the next model turn. 409 if already finished.                                                                                                                                         |
| `POST /tasks/{id}/retry`                             | Re-queues a failed or cancelled task as a new task in the same conversation                                                                                                                                                              |
| `GET /runs?task_id=&limit=`                          | Agent runs                                                                                                                                                                                                                               |
| `GET /runs/{id}`                                     | Run with its tool calls (input, output, policy decision, status)                                                                                                                                                                         |
| `GET /runs/{id}/events`                              | The run's events                                                                                                                                                                                                                         |

Event types: `task.started`, `run.started`, `model.turn`, `model.fallback`, `tool.call`,
`tool.server`, `tool.failed`, `tool.denied`, `approval.required`, `delegation.started`,
`delegation.finished`, `delegation.failed`, `run.warning`, `run.finished`, `run.failed`,
`task.succeeded`, `task.failed`, `task.cancelled`.

TypeScript mirrors of these schemas live in `packages/shared-types/src/`.

## Approvals and integrations

`/approvals` (list, counts, get, approve with the reviewed `payload_hash`, reject) and
`/integrations` (catalog with honest connection status, webhook endpoints, drafts). See
`docs/security/README.md` for the approval gateway's guarantees.

### OAuth connections (Google Workspace, Microsoft 365, Slack, HubSpot, QuickBooks)

`GET /integrations` lists every integration with `status`: `connected`, `available` (the OAuth
app is configured; an admin can connect), `error` (the provider rejected the stored access;
reconnect), `not_configured` (`detail` gives the setup steps and the redirect URI) or `planned`
(not built yet: WhatsApp Business). OAuth entries add
`oauth: true`, `account_name`, granted `scopes` and `connected_at`. Tokens are never returned.

| Method & path                                 | Who   | Result                                                                                                                                                                                                                                                                                                                                                                     |
| --------------------------------------------- | ----- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `POST /integrations/{provider}/connect`       | Admin | `{authorize_url}` for `google_workspace`, `microsoft_365`, `slack`, `hubspot` or `quickbooks`. 409 `not_configured` without the OAuth app; 503 without `CREDENTIALS_ENCRYPTION_KEY`.                                                                                                                                                                                       |
| `GET /integrations/oauth/{provider}/callback` | —     | The provider's redirect. Checks the single-use state (10 minutes, bound to the admin and organization that started it), exchanges the code (PKCE for Google and Microsoft), stores the tokens encrypted and redirects (303) to `{PUBLIC_WEB_URL}/integrations?connected=<provider>` or `?error=<code>` (`invalid_state`, `denied`, `signed_out`, `forbidden`, `provider`). |
| `DELETE /integrations/{provider}`             | Admin | Deletes the stored tokens and asks the provider to revoke them: `{revoked_by_provider}`. 404 if not connected.                                                                                                                                                                                                                                                             |

Agent tools (add them to an agent's allowlist; they work once an admin connects the account):

| Tool                    | Level | What it does                                                                                                                                         |
| ----------------------- | ----- | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| `gmail.search`          | 0     | Gmail search; sender, recipients, subject, date, snippet.                                                                                            |
| `gmail.read`            | 0     | One message's headers and plain-text body (HTML is reduced to text).                                                                                 |
| `gmail.send`            | 2     | Plain-text email. Approval required; `Message-ID` is derived from the approval id.                                                                   |
| `calendar.list_events`  | 0     | Upcoming events on the primary calendar.                                                                                                             |
| `calendar.create_event` | 2     | Event with optional attendees and invitations. Approval required; the event id is the approval id, so a retry can't create a duplicate.              |
| `outlook.search_mail`   | 0     | Outlook mail search; sender, recipients, subject, date, preview.                                                                                     |
| `outlook.read_mail`     | 0     | One message's headers and plain-text body.                                                                                                           |
| `outlook.send_mail`     | 2     | Plain-text email. Approval required; the approval id is stored on the message and Sent Items/Drafts are checked first, so a retry never sends twice. |
| `outlook.list_events`   | 0     | Upcoming events on the Outlook calendar (UTC).                                                                                                       |
| `outlook.create_event`  | 2     | Event with optional attendees (Outlook sends invitations). Approval required; Graph's `transactionId` is the approval id.                            |
| `slack.list_channels`   | 0     | Channels and whether the app is in them.                                                                                                             |
| `slack.read_channel`    | 0     | Recent messages in a channel the app was added to.                                                                                                   |
| `slack.post_message`    | 2     | Post as the app. Approval required.                                                                                                                  |

Access tokens are refreshed automatically shortly before they expire; a rotated refresh token
(Intuit, HubSpot) is stored at once. If the provider rejects the refresh token, the connection
becomes `error` and tools and imports say an admin must reconnect.

### Imports (HubSpot, QuickBooks)

| Method & path                                       | Who    | Result                                                                                                                                                                                                                                                                                                                                                               |
| --------------------------------------------------- | ------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `POST /integrations/hubspot/sync`                   | Admin  | Imports HubSpot contacts and deals into the CRM. Contacts match by HubSpot id, then by email (linked); new ones are added, empty fields filled, NEXUS values never overwritten. A deal is added only if one of its contacts is in NEXUS; its amount is exact, in the deal's or the portal's currency. Changes in HubSpot to imported deals are counted, not applied. |
| `POST /integrations/quickbooks/sync` `{start, end}` | Admin  | Imports Payments and SalesReceipts (income) and Purchases (expenses) dated in the period (at most a year, not in the future; **422** otherwise) into the Finance ledger with `source: quickbooks`. Each transaction is imported once (`Payment:<id>`); refunds and zero amounts are skipped; voided or changed transactions are reported, never re-added or edited.  |
| `GET /integrations/{provider}/syncs`                | Member | `hubspot` or `quickbooks`: the 20 latest runs with `status` (`succeeded`/`failed`), `params`, `stats` counters, `error`, who started it and when.                                                                                                                                                                                                                    |

A run is one database transaction: if the provider fails part-way, nothing from it is saved and
the run is recorded as `failed` with the reason. At most 2,000 records of each type are imported
per run (`stats.truncated`). Runs are audited as `integration.imported` / `integration.import_failed`.

## Team

| Method & path                                            | Who                   | Result                                                                                                                                    |
| -------------------------------------------------------- | --------------------- | ----------------------------------------------------------------------------------------------------------------------------------------- |
| `POST /organizations/{id}/invitations` `{email, role}`   | Admin                 | **201** with `invite_url`, returned once (only a SHA-256 of the token is stored). `owner` cannot be invited; **409** if already a member. |
| `GET /organizations/{id}/invitations`                    | Admin                 | Invitations with status `pending`, `accepted`, `revoked` or `expired` (never the link)                                                    |
| `DELETE /organizations/{id}/invitations/{invitation_id}` | Admin                 | Revokes a pending invitation                                                                                                              |
| `POST /invitations/preview` `{token}`                    | Signed in             | Organization, role, invited email and whether it matches the signed-in user                                                               |
| `POST /invitations/accept` `{token}`                     | Signed in, same email | Joins the organization. Single use; expires after 7 days. **403** for another email, **404** if invalid/used/expired.                     |
| `PATCH /organizations/{id}/members/{user_id}` `{role}`   | Admin                 | Changes a role. Only owners grant or remove `owner`; the last owner cannot step down (**409**).                                           |
| `DELETE /organizations/{id}/members/{user_id}`           | Admin, or self        | Removes a member, or leaves. The last owner cannot leave (**409**).                                                                       |

## Insights

Organization-scoped with `X-Organization-ID`. Computed in SQL from recorded rows.

| Method & path                   | Result                                                                                                         |
| ------------------------------- | -------------------------------------------------------------------------------------------------------------- |
| `GET /activity/stats?days=1-90` | Run counts by status, success rate, average duration and tokens, overall and per agent                         |
| `GET /usage?days=1-365`         | Tokens by day (zero-filled), model and source, with **estimated** cost at catalog list prices (not an invoice) |

## Workflows

Organization-scoped with `X-Organization-ID`, except the inbound webhook. Each step runs as an
ordinary task, so tool policy and approvals apply.

| Method & path                            | Who                        | Result                                                                                                                                                                                                                                                                                                                                                     |
| ---------------------------------------- | -------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `GET /workflows`, `GET /workflows/{id}`  | Anyone                     | Definitions with trigger, next scheduled run and last run status                                                                                                                                                                                                                                                                                           |
| `POST /workflows`                        | Admin                      | **201**. `trigger_type` is `manual`, `schedule` (with `schedule_interval_minutes`, 15–10080), `event`, `inbox` or `slack` (with `trigger_config`, see below). 1–10 steps of `{name, agent_id, instruction, condition}`; `condition.kind` is `always`, `previous_contains` or `previous_not_contains` with `value`. Event workflows return `hook_url` once. |
| `PATCH /workflows/{id}`                  | Admin                      | Edit, pause (`status: "paused"`) or resume. Changing steps bumps `version`.                                                                                                                                                                                                                                                                                |
| `DELETE /workflows/{id}`                 | Admin                      | **204**; **409** while a run is in progress                                                                                                                                                                                                                                                                                                                |
| `POST /workflows/{id}/hook-token`        | Admin                      | New webhook URL (returned once); the old one stops working                                                                                                                                                                                                                                                                                                 |
| `POST /workflows/{id}/runs` `{payload?}` | Member                     | **202**. Runs now as you, even while paused. **503** if Claude is not configured.                                                                                                                                                                                                                                                                          |
| `GET /workflow-runs?workflow_id=`        | Anyone                     | Recent runs                                                                                                                                                                                                                                                                                                                                                |
| `GET /workflow-runs/{run_id}`            | Anyone                     | Run with each step's state (`pending`, `skipped` with reason, or its task's status), result and task id                                                                                                                                                                                                                                                    |
| `POST /workflow-runs/{run_id}/cancel`    | The run's person, or admin | Cancels the run and its current task                                                                                                                                                                                                                                                                                                                       |
| `POST /hooks/workflows/{token}`          | Secret URL                 | **202** `{run_id}`. Body: a JSON object up to 16 KB, passed to agents as untrusted data. **404** unknown, **409** paused, **429** over 30/min, **503** without Claude.                                                                                                                                                                                     |

The worker starts due schedules and advances runs every 2 seconds. Set `PUBLIC_API_URL` so webhook
URLs point at the public API address.

**Inbox and Slack triggers.** `trigger_config` is `{provider, channel_id, match}`: `provider` is
`google_workspace` or `microsoft_365` for `inbox`, and `slack` (with a channel ID such as
`C0123ABCD`) for `slack`; `match` (optional, up to 100 characters) keeps only messages whose
sender, subject or preview (email) or text (Slack) contains it, case-insensitively. The worker polls
each active workflow every `INBOUND_POLL_INTERVAL_SECONDS` (default 120) through the organization's
connection, as the workflow's creator, and starts one run per new message with the message in
`trigger_payload` (marked untrusted). Rules:

- Only messages that arrive after the trigger was saved or the workflow was re-activated count; a
  backlog is never replayed. Changing the trigger or its config restarts from that moment.
- Mail from the connected account itself and Slack bot or system messages are skipped, so a
  workflow that sends email or posts to Slack cannot trigger itself.
- At most 5 runs start per poll and none while 5 runs of the workflow are still running; the rest
  waits for the next poll and is not dropped.
- If the creator is no longer a member, the connection is missing or revoked, or the provider
  refuses (for example the Slack app is not in the channel), nothing is skipped: `poll_error`
  explains it and the same messages are tried again next time. `last_polled_at` shows the last
  check.

## CRM

Organization-scoped with `X-Organization-ID`. Everyone reads; members create and edit; admins
delete. Money is `amount_minor` (integer minor units: cents, yen, fils) plus a 3-letter
`currency`; totals are exact sums per currency and are never converted.

| Method & path                                                  | Who             | Result                                                                                                                                                                                                                                                                                                                                         |
| -------------------------------------------------------------- | --------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `GET /crm/contacts?q=&stage=&limit=&offset=`                   | Anyone          | `{items, total}`. `q` matches name, email and company. Items include `last_interaction_at` and `open_deal_count`.                                                                                                                                                                                                                              |
| `POST /crm/contacts`                                           | Member          | **201**. `full_name`, optional `email` (unique per organization, **409**), `phone`, `company`, `job_title`, `stage`, `source`, `notes`, `next_follow_up_on`, `owner_id` (must be a member)                                                                                                                                                     |
| `GET /crm/contacts/{id}`                                       | Anyone          | Contact with `interactions` (newest first), `deals` and `referrals`                                                                                                                                                                                                                                                                            |
| `PATCH /crm/contacts/{id}`, `DELETE /crm/contacts/{id}`        | Member / Admin  | Edit; delete (**409** while the contact is on a referral or an invoice)                                                                                                                                                                                                                                                                        |
| `POST /crm/contacts/{id}/interactions`                         | Member          | **201**. `kind` (`note`, `call`, `meeting`, `email`), `summary`, optional `occurred_at`. Append-only; **422** for a future time.                                                                                                                                                                                                               |
| `GET /crm/follow-ups?within_days=7`                            | Anyone          | Contacts with a follow-up date up to N days ahead (0–90), overdue first                                                                                                                                                                                                                                                                        |
| `GET /crm/deals?stage=&contact_id=`, `POST /crm/deals`         | Anyone / Member | Stages: `new`, `qualified`, `proposal`, `negotiation`, `won`, `lost`. Moving to won or lost sets `closed_at`.                                                                                                                                                                                                                                  |
| `PATCH /crm/deals/{id}`, `DELETE /crm/deals/{id}`              | Member / Admin  | Edit (including `lost_reason`); delete                                                                                                                                                                                                                                                                                                         |
| `GET /crm/pipeline`                                            | Anyone          | Per stage: `count`, `unpriced` and `totals` per currency; `open_count`, `open_totals`, `won_count`, `lost_count`, `win_rate` (`null` with no closed deals)                                                                                                                                                                                     |
| `GET /crm/referrals?direction=&status=`, `POST /crm/referrals` | Anyone / Member | Referrals `given` or `received`: partner contact, referred contact, `chapter`, `status` (`open`, `contacted`, `converted`, `closed_lost`), value, `referred_on`. **422** if partner and referred are the same person or the date is in the future everywhere on Earth. Creating one adds a `referral` entry to the referred contact's history. |
| `GET /crm/referrals/summary?since=`                            | Anyone          | Counts given and received, conversions, business from converted referrals per currency, tally per partner                                                                                                                                                                                                                                      |
| `PATCH /crm/referrals/{id}`, `DELETE /crm/referrals/{id}`      | Member / Admin  | Update status, chapter, value, notes; delete                                                                                                                                                                                                                                                                                                   |

## Knowledge

Organization-scoped. Everyone reads and searches; members add documents; admins delete them.

| Method & path                                                       | Who            | Result                                                                                                                                                                                                                                                  |
| ------------------------------------------------------------------- | -------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `GET /knowledge/documents`                                          | Anyone         | Documents with size, section count and status                                                                                                                                                                                                           |
| `POST /knowledge/documents` `{title, text}`                         | Member         | **201**. Pasted text, up to 2 MB                                                                                                                                                                                                                        |
| `POST /knowledge/documents/upload?filename=&title=`                 | Member         | **201**. The request body is the file itself (not multipart): `.txt`, `.md`, `.markdown`, `.csv`, `.json`, `.html` or `.htm`, UTF-8 text. **413** over 2 MB; **415** for PDF, Word, binary or non-UTF-8 content.                                        |
| `GET /knowledge/documents/{id}`, `DELETE /knowledge/documents/{id}` | Anyone / Admin | Document with its sections; delete                                                                                                                                                                                                                      |
| `GET /knowledge/search?q=&limit=`                                   | Anyone         | `{mode: "full_text", match, hits}`. Each hit has a `citation` ("Title, section N"), a `snippet` with matches wrapped in `[[[` and `]]]`, and the section `content`. `match` is `all` when every word matched, or `any` when no section had all of them. |

Duplicate content returns **409** naming the existing document. Search is PostgreSQL full-text
search; semantic (vector) search needs an embeddings provider, which is not configured.

## Finance

Organization-scoped. Everyone reads. Members record transactions, import CSV files and manage
invoices. Admins set budgets, void transactions and delete draft invoices. Money is `amount_minor`
(integer minor units) plus a 3-letter `currency`. Every figure is an exact SQL sum of recorded,
non-voided transactions per currency; nothing is estimated or converted.

| Method & path                                                                             | Who             | Result                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    |
| ----------------------------------------------------------------------------------------- | --------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `GET /finance/transactions?start=&end=&kind=&category=&q=&include_voided=&limit=&offset=` | Anyone          | `{items, total}`, newest first. Voided entries are hidden unless `include_voided=true`.                                                                                                                                                                                                                                                                                                                                                                                                                                                   |
| `POST /finance/transactions`                                                              | Member          | **201**. `kind` (`income`, `expense`), `occurred_on`, `description`, `category` (default `Uncategorized`), `counterparty`, `amount_minor` (> 0), `currency`. **422** for a future date.                                                                                                                                                                                                                                                                                                                                                   |
| `POST /finance/transactions/{id}/void` `{reason}`                                         | Admin           | Marks the entry void with who and why; it stays in the ledger and is excluded from totals. **409** if already void. Voiding an invoice payment makes the invoice `sent` (unpaid) again.                                                                                                                                                                                                                                                                                                                                                   |
| `GET /finance/categories`                                                                 | Anyone          | Categories used by transactions and budgets                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               |
| `POST /finance/imports?filename=&default_currency=&preview=`                              | Member          | The request body is the CSV file. Header row with `date` (YYYY-MM-DD), `description`, `amount`; optional `currency`, `category`, `counterparty`/`payee`, `type` (`income`/`expense`, also `credit`/`debit`). Without `type`, negative amounts (`-12.30` or `(12.30)`) are expenses. `preview=true` checks and totals the file without writing. All-or-nothing: **422** `invalid_import` with `details: [{row, message}]` (up to 50) and nothing recorded; **409** if the same file was already imported; **413** over 1 MB or 5,000 rows. |
| `GET /finance/imports`                                                                    | Anyone          | Import history: file name, rows, who, when                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| `GET /finance/summary?start=&end=`                                                        | Anyone          | Defaults to month to date; at most five years. Per currency: income, expenses, net and count; totals per category and per month; `voided_excluded`.                                                                                                                                                                                                                                                                                                                                                                                       |
| `GET /finance/receivables`                                                                | Anyone          | Sent, unpaid invoices: count and totals per currency, and those past due                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| `GET /finance/budgets?month=`                                                             | Anyone          | For the month: each budget with actual expenses, `remaining_minor` (negative when over) and `used_bps` (10000 = 100%), plus expense categories that have no budget                                                                                                                                                                                                                                                                                                                                                                        |
| `PUT /finance/budgets`, `DELETE /finance/budgets/{id}`                                    | Admin           | Set (create or replace) a monthly budget per category and currency; remove it                                                                                                                                                                                                                                                                                                                                                                                                                                                             |
| `GET /finance/invoices?status=`, `POST /finance/invoices`                                 | Anyone / Member | **201** creates a draft: `number` (unique per organization, **409**), `contact_id`, `issue_date`, `due_date`, `currency`, `lines` (`description`, `quantity`, `unit_amount_minor`), `tax_rate_bps`, `notes`. Line amount = quantity × unit; tax is rounded half up once, on the subtotal.                                                                                                                                                                                                                                                 |
| `GET /finance/invoices/{id}`, `PATCH /finance/invoices/{id}`                              | Anyone / Member | Read; edit (drafts only, **409** otherwise). Includes `overdue` and `payment_transaction_id`.                                                                                                                                                                                                                                                                                                                                                                                                                                             |
| `POST /finance/invoices/{id}/sent`                                                        | Member          | Records that you sent it. NEXUS does not email invoices.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| `POST /finance/invoices/{id}/payment` `{paid_on, category}`                               | Member          | Marks it paid and adds an income transaction for exactly the invoice total                                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| `POST /finance/invoices/{id}/void`, `DELETE /finance/invoices/{id}`                       | Member / Admin  | Void an unpaid invoice (**409** if paid: void the payment first); delete a draft                                                                                                                                                                                                                                                                                                                                                                                                                                                          |

## Marketing

Organization-scoped. Everyone reads. Members manage campaigns and content, submit content for
review, schedule it and record publication and results. Admins review content and delete. NEXUS
never posts or emails: "published" records what a person did, and results are only figures people
enter, each with its source.

| Method & path                                                                | Who             | Result                                                                                                                                                                                                                                                                                                                                                          |
| ---------------------------------------------------------------------------- | --------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `GET /marketing/overview`                                                    | Anyone          | Counts of campaigns and content by status, `awaiting_review`, `scheduled_next_7_days`, `published_last_30_days`, and recorded result totals                                                                                                                                                                                                                     |
| `GET /marketing/campaigns?status=`, `POST /marketing/campaigns`              | Anyone / Member | **201**. `name` (unique per organization, **409**), `objective`, `status` (`planned`, `active`, `completed`, `archived`), `start_on`, `end_on`, `budget_minor`, `currency`, `owner_id`. Each campaign includes `content_counts` and `results` totals.                                                                                                           |
| `GET /marketing/campaigns/{id}`, `PATCH /marketing/campaigns/{id}`           | Anyone / Member | Read; edit any field                                                                                                                                                                                                                                                                                                                                            |
| `DELETE /marketing/campaigns/{id}`                                           | Admin           | **409** while it has content                                                                                                                                                                                                                                                                                                                                    |
| `GET /marketing/content?campaign_id=&status=&channel=&start=&end=&q=&limit=` | Anyone          | `start`/`end` filter on publication time, else scheduled time (the calendar)                                                                                                                                                                                                                                                                                    |
| `POST /marketing/content`                                                    | Member          | **201**. `channel` (`email`, `blog`, `linkedin`, `x`, `facebook`, `instagram`, `newsletter`, `other`), `title`, `body`, `campaign_id`, `status` (`idea` or `draft` only). Returns `content_hash`.                                                                                                                                                               |
| `GET /marketing/content/{id}`, `PATCH /marketing/content/{id}`               | Anyone / Member | Read with `results` and `totals`; edit. Changing channel, title or body of approved or scheduled content returns it to `draft` and clears the schedule. **409** for published or cancelled content.                                                                                                                                                             |
| `POST /marketing/content/{id}/submit`                                        | Member          | Draft → `in_review`. **422** if the body is empty.                                                                                                                                                                                                                                                                                                              |
| `POST /marketing/content/{id}/review` `{approve, content_hash, note}`        | Admin           | Approve or send back (a note is required to send back). **409** if `content_hash` isn't the current hash: the content changed after the reviewer saw it.                                                                                                                                                                                                        |
| `POST /marketing/content/{id}/schedule` `{scheduled_for}`                    | Member          | Needs a valid approval; a future time with a zone offset. `null` unschedules. Nothing is posted at that time.                                                                                                                                                                                                                                                   |
| `POST /marketing/content/{id}/published` `{published_at, url}`               | Member          | Records that a person published the approved content. `published_at` defaults to now and can't be in the future.                                                                                                                                                                                                                                                |
| `POST /marketing/content/{id}/cancel`, `DELETE /marketing/content/{id}`      | Member / Admin  | Cancel; delete (not published content)                                                                                                                                                                                                                                                                                                                          |
| `POST /marketing/content/{id}/results`                                       | Member          | **201** with the content detail. Published content only (**409**). `period_start`, `period_end`, `impressions`, `clicks`, `conversions`, `spend_minor`, `currency`, `source` (required), `note`. Unrecorded measures stay `null`. **422** for an inverted period, a period ending before publication or in the future, no figures, or clicks above impressions. |
| `DELETE /marketing/results/{id}`                                             | Admin           | Results are never edited; correct them by deleting and re-entering                                                                                                                                                                                                                                                                                              |

Totals: `impressions`, `clicks` and `conversions` are `null` when nobody recorded them;
`click_through_bps` (10000 = 100%) only counts entries with both impressions and clicks; `spend`
is per currency.

## Operations

Organization-scoped and read-only; everyone in the organization reads. Measured from recorded
tasks, approvals, workflow runs and module records. Durations are whole seconds (medians via
SQL `percentile_cont`), rates are basis points (10000 = 100%), and `null` means there was
nothing to measure.

| Method & path                    | Who    | Result                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                             |
| -------------------------------- | ------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `GET /operations/overview?days=` | Anyone | `days` 1–365 (default 30). `tasks`: created, succeeded, failed, cancelled in the period; current queued, running and `stalled` (running past its worker lease); oldest queued age; success rate; median wait and run time; failures by error code. `approvals`: pending, oldest pending age, expiring within 24 h, decided and median decision time, expired unanswered, per tool. `workflows`: per workflow runs by status, success rate, median duration, last run, top error, `schedule_late` (an active schedule more than 10 minutes overdue). `steps`: per workflow step, tasks, failures, median wait and run time. `backlog`: queued tasks, pending approvals, overdue follow-ups, open deals past expected close, overdue sent invoices, content in review (counts are current; "today" is the UTC date). `findings`: rule-based observations, critical first, each with `evidence` and an in-app `href`. |

Finding rules: stalled tasks and late schedules (critical); a task queued 15 minutes or more,
a workflow with at least 4 finished runs failing 25% or more, an error code seen 3 or more
times, an approval pending a day or more, expired approvals and overdue invoices (warning);
a workflow step taking at least twice as long as the next slowest (3 or more samples each),
overdue follow-ups and deals past their close date (info).

## Executive

Organization-scoped. Everyone in the organization reads; members request briefings; admins
delete them. Figures come from the Finance, CRM, Marketing and Operations services, so they
match those pages exactly. `scopes` says which period each section covers: `finance`, `won`
and `customers` (new contacts) use the chosen period; `receivables`, `pipeline` and
`marketing` are the current state; `referrals` count from the period start; `operations`
covers the last N days up to now, where N runs from the period start (1–365).

| Method & path                         | Who    | Result                                                                                                                                                                                                                                                                                                                                                                                                                                           |
| ------------------------------------- | ------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `GET /executive/overview?start=&end=` | Anyone | Defaults to month to date (UTC); at most five years; start after end → 422. Returns per-currency income, expenses and net; receivables; pipeline; deals won in the period; referrals; new contacts and customers; marketing overview; an operations headline; and `risks` (critical first), each with `evidence` and an in-app `href`.                                                                                                           |
| `POST /executive/reports`             | Member | `{start?, end?, agent_id?}`. 202. Snapshots the overview with its sha256 (`facts_hash`) and queues a task for the given agent or the first active Executive Agent (409 `no_agent` if there is none). The task input is a plain-text fact sheet, fenced as data, asking for a briefing that quotes only those figures and puts recommendations under "Suggestions (AI)". Needs the model configured (503) and counts toward the task limit (429). |
| `GET /executive/reports?limit=`       | Anyone | Newest first. `status` and `narrative` come from the linked task at read time (`unavailable` if that task was deleted).                                                                                                                                                                                                                                                                                                                          |
| `GET /executive/reports/{id}`         | Anyone | Adds `facts` (the snapshot) and `fact_sheet` (what the agent was given). `facts_intact` is false if the stored facts no longer match `facts_hash`. `unverified_numbers` lists numbers in the narrative that are not in the fact sheet (single digits ignored).                                                                                                                                                                                   |
| `DELETE /executive/reports/{id}`      | Admin  | 204. Deletes the snapshot; the agent run stays in Tasks. Audited.                                                                                                                                                                                                                                                                                                                                                                                |

Risk rules: expenses exceeded income in a currency for the period; a budget line over budget
in the month of the period end; overdue sent invoices; open deals past their expected close
date (warnings); plus the Operations findings of critical and warning severity.

## Planned endpoint groups

WhatsApp Business; Xero; plans and billing.
