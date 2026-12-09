# Enterprise Administration

A platform that lets software act for a business must make it clear who may do what, keep a record of what was done, and put limits on how much can be consumed. This chapter covers the administration features that do this: organizations and roles, invitations, the organization's agent-action policy, two-factor enforcement, the audit log, and plans with their limits.

## Organizations and roles

Every piece of business data belongs to an **organization** (a tenant). A person can belong to several organizations, with one **membership** in each, and chooses the active organization in the interface; the browser sends it to the API in the `X-Organization-ID` header, and the API checks the membership on every request.

Table: Built-in roles (`MembershipRole`, most privileged first)

| Role | Can do | Cannot do |
| --- | --- | --- |
| Owner | Everything an admin can; grant and remove the owner role | Leave the organization without another owner |
| Admin | Manage members and invitations (up to admin), agents, workflows, integrations, policy, budgets, exchange rates; decide approvals; void transactions; delete records; read and export the audit log | Grant or remove the owner role |
| Member | Submit tasks; create and edit CRM, finance, marketing and knowledge records; run workflows; import CSVs | Decide approvals; delete records; change agents or policy |
| Viewer | Read the organization's data, operations and activity | Submit tasks or change data |

Roles are ranked, and the rank is defined twice — in Python and in a SQL function `app_role_rank` — so that the API's dependency checks (`require_role`) and the database's row-level-security policies agree (Chapter 22). The **roles** screen shows this matrix to administrators.

![Members of the demo organization: each person's name, email, role and when they joined, with pending invitations and their expiry, and actions to change roles, remove members or revoke invitations. Captured from the local development build on 2026-12-08 (dark theme).](../assets/screenshots/21-1-members.png "Members")

![The roles reference shown to administrators: what owners, admins, members and viewers can do. Captured on 2026-12-08.](../assets/screenshots/21-1b-roles.png "Roles")

### Ownership rules

`services/team.py` states three rules, enforced both in the service and by row-level security:

- Only admins and owners manage members.
- Only owners can grant or revoke the owner role.
- An organization always keeps **at least one owner**, checked under a row lock so that two owners cannot demote each other at the same moment (`test_role_changes_and_owner_protection`).

### Invitations

An admin invites a person by email with a role. Ownership cannot be granted by invitation ("promote a member instead"), and only admins and owners can invite admins. The invitation token is 256 bits (`secrets.token_urlsafe(32)`); only its hash is stored; it expires after **7 days** (`INVITE_TTL`); it can be revoked; and acceptance locks the invitation row so it can be used only once. The invitation is **not emailed** by the platform: the inviting admin is shown the invitation link once and shares it. The invited person must sign in with a verified email address that matches the invitation — verification proves the link reached them (`test_invitation_lifecycle`, `test_invitation_rules`).

## Organization settings and policy

![Organization settings: the organization's name and the agent-action policy — automatic Level 1 actions, approval expiry in hours, and the two-factor requirement for members. Captured on 2026-12-08.](../assets/screenshots/21-2-organization.png "Organization settings")

Table: Organization policy (`OrganizationPolicy`)

| Setting | Default | Range | Effect |
| --- | --- | --- | --- |
| `auto_execute_level_1` | Off | On / off | When on, internal writes (Level 1) run without approval; Level 2 always needs approval |
| `approval_ttl_hours` | 24 | 1–168 | How long an approval request stays open before it expires |
| `require_two_factor` | Off | On / off | Members without two-factor sign-in cannot open the organization until they enable it (403 `two_factor_required`) |

Each change is audited with the old and new values. Admins can also apply an **industry pack** (Chapter 30), which adds agents and manual workflows suited to a type of business.

![Personal preferences: theme, display name and the person's own security settings, including two-factor authentication with authenticator apps and recovery codes. Captured on 2026-12-08.](../assets/screenshots/21-3-preferences.png "Preferences")

## The audit log

![The audit log: time, person, action, resource and details, filterable, with CSV export for admins. Captured on 2026-12-08 from the demo organization, which held 94 entries.](../assets/screenshots/21-4-audit-log.png "Audit log")

The audit log (`audit_logs`) records who did what, when, from where: organization, actor, action (for example `task.created`, `approval.approved`, `approval.executed`, `workflow.updated`, `finance.transaction_voided`), resource type and id, details (JSON), IP address, user agent and request id.

Two properties make it trustworthy:

1. **Same transaction.** `audit.record` adds the entry to the caller's transaction, so the action and its audit entry commit — or roll back — together. There is no window in which an action happened but was not logged.
2. **Append-only by grant.** The application's database role has only `SELECT` and `INSERT` on `audit_logs` (migration `0002`): even a compromised application process cannot update or delete entries through its own connection.

Admins can read the log (`GET /audit-logs`, 50 per page, up to 100) and export it as CSV (`/audit-logs/export`, up to 50,000 rows, oldest first, optionally by time range). The export itself is audited.

> **Analysis.** The audit design matches what governance frameworks ask of AI-assisted actions: the EU AI Act's human-oversight article expects overseers to be able to understand and intervene [E105], and NIST's generative-AI profile emphasises traceability [E103]. What it does not provide is tamper-*evidence* against a database administrator (for example a hash chain or external log shipping); that is listed as a future enhancement (Chapter 41).

## Plans and limits

![Plan and usage: the organization's plan and its limits, with current counts of members (including pending invitations), agents, workflows and knowledge documents, and model tokens used this calendar month. Captured on 2026-12-08.](../assets/screenshots/21-5-plan-usage.png "Plan and usage")

Table: Plan limits (`core/plans.py`)

| Limit | Free | Team | Business |
| --- | --- | --- | --- |
| Members (including pending invitations) | 5 | 50 | 500 |
| Agents | 10 | 100 | 1,000 |
| Workflows | 10 | 200 | 2,000 |
| Knowledge documents | 100 | 5,000 | 50,000 |
| Model tokens per calendar month (UTC) | 1,000,000 | 25,000,000 | 250,000,000 |

![Plan limit check: before creating a member invitation, agent, workflow or document, the service takes a transaction-scoped advisory lock for the organization, counts the real rows and refuses with 403 `plan_limit_reached` if the limit would be exceeded; model work is refused once the month's recorded tokens reach the limit. Source: `docs/architecture/flows.md` ("Plan limit check"), rendered unchanged.](../diagrams/svg/repo-flows-plan-limit-check.svg "Plan limit check")

Limits are enforced by the API, never only in the browser. Counts are taken **from the database at the moment of the action**, under a transaction-scoped advisory lock (`pg_advisory_xact_lock`) so that two simultaneous requests cannot both slip under the limit. The monthly token limit sums the recorded provider token counts for the current calendar month; it stops new tasks at submission and stops queued work when it starts (`test_monthly_token_limit_stops_new_model_work`, `test_queued_work_stops_at_the_token_limit`).

**Online billing is not connected.** An operator changes an organization's plan from the command line (`python -m app.cli set-plan`); no person in the web app — not even an owner — can change it (`test_only_an_operator_changes_the_plan`). The plan names and limits are technical settings; they are not published prices (Chapter 36 discusses pricing hypotheses).

## Status

Table: Administration capabilities and their status

| Capability | Status |
| --- | --- |
| Multi-organization membership with four roles, enforced in API and database | Implemented and verified |
| Invitations with hashed tokens, expiry, revocation, single use | Implemented and verified (links are shared by the admin; sending invitation emails is not implemented) |
| Owner protection | Implemented and verified |
| Agent-action policy and two-factor enforcement | Implemented and verified |
| Same-transaction, append-only audit log with CSV export | Implemented and verified |
| Plan limits with locked real counts and monthly token limit | Implemented and verified (6 tests in `test_plans.py`) |
| Online billing and self-service plan changes | Not implemented |
| SSO (SAML/OIDC), SCIM provisioning, custom roles | Not implemented; proposed future enhancement |
