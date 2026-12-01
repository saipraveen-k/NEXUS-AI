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

TypeScript mirrors of these schemas live in `packages/shared-types/src/`.

## Planned endpoint groups

`/agents`, `/tasks`, `/runs`, `/approvals`, `/knowledge`, `/integrations`, `/usage`, `/settings`,
plus invitations and membership management.
