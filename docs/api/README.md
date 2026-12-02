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

| Method & path         | Body                               | Result                                                                                    |
| --------------------- | ---------------------------------- | ----------------------------------------------------------------------------------------- |
| `POST /auth/register` | `{email, password, full_name}`     | **201** `{user}` and sets cookies. 409 if the email exists.                               |
| `POST /auth/login`    | `{email, password}`                | **200** `{user}` and sets cookies. 401 with a generic message. 429 when rate limited.     |
| `POST /auth/refresh`  | none (uses `nexus_refresh` cookie) | **200** `{user}`, rotated cookies. Reusing an old token → 401 and the session is revoked. |
| `POST /auth/logout`   | none                               | **204**. Revokes the session and clears cookies.                                          |

Tokens are **never** returned in response bodies.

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

## Planned endpoint groups

Workflows, knowledge, business intelligence modules, OAuth integrations, plans and billing.
