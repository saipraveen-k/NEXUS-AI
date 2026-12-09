# Appendix C — API Endpoint Catalog

This catalog lists every HTTP route of the API with its handler, source line and access level. Chapter 32 explains the API conventions (versioning, error envelope, request ids, authentication).

_Generated from the code on 2026-12-08. Base commit `9728c4e feat: Integrate Google Gemini AI provider and update related components` plus the uncommitted working tree._

**164 routes** in 19 route modules under `apps/api/app/api/v1/routes/`, all mounted at `/api/v1` (`apps/api/app/api/v1/router.py`). Access levels were read from each route's FastAPI dependencies (`require_role`, `get_org_context`, `get_principal`); routes scoped by an organization id in the path check membership in `PathOrgDep`.

Table: API routes

| Access                                       | Routes |
| -------------------------------------------- | ------ |
| org member (any role)                        | 54     |
| admin+                                       | 40     |
| member+                                      | 32     |
| signed in                                    | 15     |
| public                                       | 13     |
| member of the org in the path (`PathOrgDep`) | 10     |

## agents (10)

Source: `apps/api/app/api/v1/routes/agents.py`

Table: API routes — agents (10)

| Method | Path                                        | Handler (line)              | Access                | Summary                                                                |
| ------ | ------------------------------------------- | --------------------------- | --------------------- | ---------------------------------------------------------------------- |
| GET    | `/api/v1/agents`                            | `list_agents` (71)          | org member (any role) |                                                                        |
| POST   | `/api/v1/agents`                            | `create_agent` (76)         | admin+                | Create a custom agent (version 1)                                      |
| POST   | `/api/v1/agents/from-template`              | `create_from_template` (95) | admin+                | Add one of the built-in agents to this organization                    |
| GET    | `/api/v1/agents/industry-packs`             | `list_industry_packs` (120) | org member (any role) | Starter sets of agents and workflows for common types of business      |
| POST   | `/api/v1/agents/industry-packs/{key}/apply` | `apply_industry_pack` (130) | admin+                | Add a pack's agents and manual workflows to this organization (admins) |
| GET    | `/api/v1/agents/{agent_id}`                 | `read_agent` (151)          | org member (any role) |                                                                        |
| PATCH  | `/api/v1/agents/{agent_id}`                 | `update_agent` (156)        | admin+                | Rename, re-describe, enable or disable an agent                        |
| GET    | `/api/v1/agents/{agent_id}/versions`        | `list_versions` (174)       | org member (any role) |                                                                        |
| POST   | `/api/v1/agents/{agent_id}/versions`        | `create_version` (185)      | admin+                | Save a new configuration version (previous versions stay immutable)    |
| POST   | `/api/v1/agents/{agent_id}/test`            | `test_agent` (209)          | admin+                | Run the agent's current version once against its real model (no tools) |

## ai (2)

Source: `apps/api/app/api/v1/routes/ai.py`

Table: API routes — ai (2)

| Method | Path                        | Handler (line)         | Access    | Summary                                                                     |
| ------ | --------------------------- | ---------------------- | --------- | --------------------------------------------------------------------------- |
| GET    | `/api/v1/ai/catalog`        | `read_catalog` (88)    | signed in | Models, tools and agent templates available to agents, plus provider status |
| POST   | `/api/v1/ai/provider/check` | `check_provider` (149) | admin+    | Verify every configured AI provider now (no tokens are spent)               |

## approvals (5)

Source: `apps/api/app/api/v1/routes/approvals.py`

Table: API routes — approvals (5)

| Method | Path                                      | Handler (line)         | Access                | Summary                                                |
| ------ | ----------------------------------------- | ---------------------- | --------------------- | ------------------------------------------------------ |
| GET    | `/api/v1/approvals`                       | `list_approvals` (25)  | org member (any role) |                                                        |
| GET    | `/api/v1/approvals/counts`                | `approval_counts` (37) | org member (any role) |                                                        |
| GET    | `/api/v1/approvals/{approval_id}`         | `read_approval` (42)   | org member (any role) |                                                        |
| POST   | `/api/v1/approvals/{approval_id}/approve` | `approve` (49)         | admin+                | Approve the exact reviewed payload and execute it once |
| POST   | `/api/v1/approvals/{approval_id}/reject`  | `reject` (78)          | admin+                |                                                        |

## audit_logs (2)

Source: `apps/api/app/api/v1/routes/audit_logs.py`

Table: API routes — audit_logs (2)

| Method | Path                        | Handler (line)              | Access | Summary                                                   |
| ------ | --------------------------- | --------------------------- | ------ | --------------------------------------------------------- |
| GET    | `/api/v1/audit-logs`        | `read_audit_logs` (18)      | admin+ | Audit trail of the selected organization (admin or owner) |
| GET    | `/api/v1/audit-logs/export` | `export_audit_log_csv` (43) | admin+ | Download the audit trail as CSV (admin or owner)          |

## auth (18)

Source: `apps/api/app/api/v1/routes/auth.py`

Table: API routes — auth (18)

| Method | Path                                  | Handler (line)                | Access    | Summary                                                                         |
| ------ | ------------------------------------- | ----------------------------- | --------- | ------------------------------------------------------------------------------- |
| POST   | `/api/v1/auth/register`               | `register` (76)               | public    | Create an account and sign in                                                   |
| POST   | `/api/v1/auth/login`                  | `login` (97)                  | public    | Sign in (may ask for a two-factor code)                                         |
| POST   | `/api/v1/auth/login/mfa`              | `login_mfa` (120)             | public    | Finish signing in with an authenticator or recovery code                        |
| POST   | `/api/v1/auth/mfa/setup`              | `mfa_setup` (140)             | signed in | Start two-factor setup: a new authenticator secret (not active until confirmed) |
| POST   | `/api/v1/auth/mfa/enable`             | `mfa_enable` (160)            | signed in | Confirm setup with a code; turns two-factor sign-in on                          |
| POST   | `/api/v1/auth/mfa/disable`            | `mfa_disable` (178)           | signed in | Turn two-factor sign-in off (password and a code required)                      |
| POST   | `/api/v1/auth/mfa/recovery-codes`     | `mfa_recovery_codes` (194)    | signed in | Replace the recovery codes (the old ones stop working)                          |
| POST   | `/api/v1/auth/refresh`                | `refresh` (214)               | public    | Rotate the refresh token and issue a new access token                           |
| POST   | `/api/v1/auth/logout`                 | `logout` (236)                | public    | Sign out this device                                                            |
| GET    | `/api/v1/auth/options`                | `options` (265)               | public    | What this server supports                                                       |
| POST   | `/api/v1/auth/verify-email`           | `verify_email` (274)          | public    | Confirm an email address with the link token                                    |
| POST   | `/api/v1/auth/verify-email/resend`    | `resend_verification` (288)   | signed in | Send a new verification link to the signed-in user                              |
| POST   | `/api/v1/auth/password/forgot`        | `forgot_password` (301)       | public    | Email a password reset link (same answer whether or not the account exists)     |
| POST   | `/api/v1/auth/password/reset`         | `reset_password` (322)        | public    | Set a new password with the link token; signs out every device                  |
| POST   | `/api/v1/auth/password/change`        | `change_password` (336)       | signed in | Change the password; signs out every other device                               |
| GET    | `/api/v1/auth/sessions`               | `list_sessions` (358)         | signed in | Your signed-in devices                                                          |
| DELETE | `/api/v1/auth/sessions/{session_id}`  | `revoke_session` (373)        | signed in | Sign out one of your other devices                                              |
| POST   | `/api/v1/auth/sessions/revoke-others` | `revoke_other_sessions` (390) | signed in | Sign out every device except this one                                           |

## connections (9)

Source: `apps/api/app/api/v1/routes/connections.py`

Table: API routes — connections (9)

| Method | Path                                             | Handler (line)               | Access                | Summary                                                                           |
| ------ | ------------------------------------------------ | ---------------------------- | --------------------- | --------------------------------------------------------------------------------- |
| POST   | `/api/v1/integrations/{provider}/connect`        | `connect` (79)               | admin+                | Start connecting (returns the provider's authorization URL)                       |
| GET    | `/api/v1/integrations/oauth/{provider}/callback` | `callback` (103)             | public                |                                                                                   |
| DELETE | `/api/v1/integrations/{provider}`                | `disconnect` (154)           | admin+                | Disconnect: delete the stored tokens and ask the provider to revoke them          |
| POST   | `/api/v1/integrations/hubspot/sync`              | `sync_hubspot` (177)         | admin+                | Import HubSpot contacts and deals into the CRM (adds and fills, never overwrites) |
| POST   | `/api/v1/integrations/quickbooks/sync`           | `sync_quickbooks` (193)      | admin+                | Import QuickBooks payments, sales receipts and expenses into the Finance ledger   |
| GET    | `/api/v1/integrations/{provider}/syncs`          | `list_syncs` (215)           | org member (any role) | Recent import runs (newest first)                                                 |
| GET    | `/api/v1/integrations/{provider}/schedule`       | `read_sync_schedule` (227)   | org member (any role) | The recurring import schedule (null when none is set)                             |
| PUT    | `/api/v1/integrations/{provider}/schedule`       | `save_sync_schedule` (239)   | admin+                | Run this import every few hours, as you (admins)                                  |
| DELETE | `/api/v1/integrations/{provider}/schedule`       | `delete_sync_schedule` (261) | admin+                | Stop the recurring import (admins)                                                |

## crm (17)

Source: `apps/api/app/api/v1/routes/crm.py`

Table: API routes — crm (17)

| Method | Path                                             | Handler (line)                | Access                | Summary                                                                  |
| ------ | ------------------------------------------------ | ----------------------------- | --------------------- | ------------------------------------------------------------------------ |
| GET    | `/api/v1/crm/contacts`                           | `list_contacts` (52)          | org member (any role) |                                                                          |
| POST   | `/api/v1/crm/contacts`                           | `create_contact` (64)         | member+               |                                                                          |
| GET    | `/api/v1/crm/follow-ups`                         | `list_follow_ups` (73)        | org member (any role) | Contacts with a follow-up due within N days (overdue first)              |
| GET    | `/api/v1/crm/contacts/{contact_id}`              | `read_contact` (87)           | org member (any role) |                                                                          |
| PATCH  | `/api/v1/crm/contacts/{contact_id}`              | `update_contact` (94)         | member+               |                                                                          |
| DELETE | `/api/v1/crm/contacts/{contact_id}`              | `delete_contact` (105)        | admin+                |                                                                          |
| POST   | `/api/v1/crm/contacts/{contact_id}/interactions` | `log_interaction` (113)       | member+               | Log a call, meeting, email or note (append-only)                         |
| GET    | `/api/v1/crm/deals`                              | `list_deals` (133)            | org member (any role) |                                                                          |
| POST   | `/api/v1/crm/deals`                              | `create_deal` (144)           | member+               |                                                                          |
| GET    | `/api/v1/crm/pipeline`                           | `read_pipeline` (151)         | org member (any role) | Deal counts and exact totals per stage and currency                      |
| PATCH  | `/api/v1/crm/deals/{deal_id}`                    | `update_deal` (161)           | member+               |                                                                          |
| DELETE | `/api/v1/crm/deals/{deal_id}`                    | `delete_deal` (168)           | admin+                |                                                                          |
| GET    | `/api/v1/crm/referrals`                          | `list_referrals` (179)        | org member (any role) |                                                                          |
| POST   | `/api/v1/crm/referrals`                          | `create_referral` (190)       | member+               |                                                                          |
| GET    | `/api/v1/crm/referrals/summary`                  | `read_referral_summary` (199) | org member (any role) | Referral counts, conversions and closed business from recorded referrals |
| PATCH  | `/api/v1/crm/referrals/{referral_id}`            | `update_referral` (211)       | member+               |                                                                          |
| DELETE | `/api/v1/crm/referrals/{referral_id}`            | `delete_referral` (222)       | admin+                |                                                                          |

## executive (5)

Source: `apps/api/app/api/v1/routes/executive.py`

Table: API routes — executive (5)

| Method | Path                                    | Handler (line)       | Access                | Summary                                                             |
| ------ | --------------------------------------- | -------------------- | --------------------- | ------------------------------------------------------------------- |
| GET    | `/api/v1/executive/overview`            | `read_overview` (35) | org member (any role) | Exact figures from every module for a period, with rule-based risks |
| POST   | `/api/v1/executive/reports`             | `create_report` (52) | member+               | Snapshot the figures and ask the Executive agent for a briefing     |
| GET    | `/api/v1/executive/reports`             | `list_reports` (75)  | org member (any role) |                                                                     |
| GET    | `/api/v1/executive/reports/{report_id}` | `read_report` (84)   | org member (any role) |                                                                     |
| DELETE | `/api/v1/executive/reports/{report_id}` | `delete_report` (91) | admin+                |                                                                     |

## finance (22)

Source: `apps/api/app/api/v1/routes/finance.py`

Table: API routes — finance (22)

| Method | Path                                                 | Handler (line)                 | Access                | Summary                                                             |
| ------ | ---------------------------------------------------- | ------------------------------ | --------------------- | ------------------------------------------------------------------- |
| GET    | `/api/v1/finance/transactions`                       | `list_transactions` (53)       | org member (any role) |                                                                     |
| POST   | `/api/v1/finance/transactions`                       | `create_transaction` (79)      | member+               |                                                                     |
| POST   | `/api/v1/finance/transactions/{transaction_id}/void` | `void_transaction` (91)        | admin+                | Void a transaction (it stays in the ledger, excluded from totals)   |
| GET    | `/api/v1/finance/categories`                         | `list_categories` (109)        | org member (any role) |                                                                     |
| POST   | `/api/v1/finance/imports`                            | `import_transactions` (114)    | member+               | Import transactions from a CSV file (request body is the file)      |
| GET    | `/api/v1/finance/imports`                            | `list_imports` (149)           | org member (any role) |                                                                     |
| GET    | `/api/v1/finance/summary`                            | `read_summary` (157)           | org member (any role) | Income, expenses and net per currency, by category and by month     |
| GET    | `/api/v1/finance/exchange-rates`                     | `list_exchange_rates` (188)    | org member (any role) | Exchange rates recorded by this organization, newest first          |
| POST   | `/api/v1/finance/exchange-rates`                     | `create_exchange_rate` (198)   | admin+                | Record an exchange rate (admins): 1 base = rate quote from a date   |
| DELETE | `/api/v1/finance/exchange-rates/{rate_id}`           | `delete_exchange_rate` (211)   | admin+                | Delete a recorded exchange rate (admins)                            |
| GET    | `/api/v1/finance/receivables`                        | `read_receivables` (223)       | org member (any role) |                                                                     |
| GET    | `/api/v1/finance/budgets`                            | `read_budgets` (231)           | org member (any role) |                                                                     |
| PUT    | `/api/v1/finance/budgets`                            | `set_budget` (238)             | admin+                | Set a monthly budget                                                |
| DELETE | `/api/v1/finance/budgets/{budget_id}`                | `delete_budget` (245)          | admin+                |                                                                     |
| GET    | `/api/v1/finance/invoices`                           | `list_invoices` (256)          | org member (any role) |                                                                     |
| POST   | `/api/v1/finance/invoices`                           | `create_invoice` (265)         | member+               |                                                                     |
| GET    | `/api/v1/finance/invoices/{invoice_id}`              | `read_invoice` (274)           | org member (any role) |                                                                     |
| PATCH  | `/api/v1/finance/invoices/{invoice_id}`              | `update_invoice` (279)         | member+               |                                                                     |
| POST   | `/api/v1/finance/invoices/{invoice_id}/sent`         | `mark_invoice_sent` (290)      | member+               | Record that you sent the invoice (NEXUS does not send it)           |
| POST   | `/api/v1/finance/invoices/{invoice_id}/payment`      | `record_invoice_payment` (302) | member+               | Record full payment; adds an income transaction for the exact total |
| POST   | `/api/v1/finance/invoices/{invoice_id}/void`         | `void_invoice` (318)           | member+               |                                                                     |
| DELETE | `/api/v1/finance/invoices/{invoice_id}`              | `delete_invoice` (325)         | admin+                |                                                                     |

## health (2)

Source: `apps/api/app/api/v1/routes/health.py`

Table: API routes — health (2)

| Method | Path                   | Handler (line)   | Access | Summary         |
| ------ | ---------------------- | ---------------- | ------ | --------------- |
| GET    | `/api/v1/health`       | `liveness` (24)  | public | Liveness probe  |
| GET    | `/api/v1/health/ready` | `readiness` (39) | public | Readiness probe |

## integrations (8)

Source: `apps/api/app/api/v1/routes/integrations.py`

Table: API routes — integrations (8)

| Method | Path                                                        | Handler (line)                | Access                | Summary                                                         |
| ------ | ----------------------------------------------------------- | ----------------------------- | --------------------- | --------------------------------------------------------------- |
| GET    | `/api/v1/integrations`                                      | `list_integrations` (131)     | org member (any role) |                                                                 |
| GET    | `/api/v1/integrations/webhooks`                             | `list_webhooks` (168)         | org member (any role) |                                                                 |
| POST   | `/api/v1/integrations/webhooks`                             | `create_webhook` (176)        | admin+                | Add an outbound webhook endpoint (secret returned once)         |
| PATCH  | `/api/v1/integrations/webhooks/{endpoint_id}`               | `update_webhook` (230)        | admin+                |                                                                 |
| POST   | `/api/v1/integrations/webhooks/{endpoint_id}/rotate-secret` | `rotate_webhook_secret` (265) | admin+                |                                                                 |
| POST   | `/api/v1/integrations/webhooks/{endpoint_id}/test`          | `test_webhook` (290)          | admin+                | Send a signed test event (an admin action, not an agent action) |
| GET    | `/api/v1/drafts`                                            | `list_drafts` (344)           | org member (any role) |                                                                 |
| PATCH  | `/api/v1/drafts/{draft_id}`                                 | `update_draft` (361)          | member+               |                                                                 |

## knowledge (6)

Source: `apps/api/app/api/v1/routes/knowledge.py`

Table: API routes — knowledge (6)

| Method | Path                                        | Handler (line)           | Access                | Summary                                                            |
| ------ | ------------------------------------------- | ------------------------ | --------------------- | ------------------------------------------------------------------ |
| GET    | `/api/v1/knowledge/documents`               | `list_documents` (30)    | org member (any role) |                                                                    |
| POST   | `/api/v1/knowledge/documents`               | `add_text_document` (35) | member+               | Add a document from pasted text                                    |
| POST   | `/api/v1/knowledge/documents/upload`        | `upload_document` (60)   | member+               | Upload a PDF, Word (.docx) or text file (request body is the file) |
| GET    | `/api/v1/knowledge/documents/{document_id}` | `read_document` (99)     | org member (any role) |                                                                    |
| DELETE | `/api/v1/knowledge/documents/{document_id}` | `delete_document` (110)  | admin+                |                                                                    |
| GET    | `/api/v1/knowledge/search`                  | `search` (122)           | org member (any role) | Keyword search across the organization's documents, with citations |

## marketing (18)

Source: `apps/api/app/api/v1/routes/marketing.py`

Table: API routes — marketing (18)

| Method | Path                                               | Handler (line)           | Access                | Summary                                                                     |
| ------ | -------------------------------------------------- | ------------------------ | --------------------- | --------------------------------------------------------------------------- |
| GET    | `/api/v1/marketing/overview`                       | `read_overview` (45)     | org member (any role) |                                                                             |
| GET    | `/api/v1/marketing/campaigns`                      | `list_campaigns` (53)    | org member (any role) |                                                                             |
| POST   | `/api/v1/marketing/campaigns`                      | `create_campaign` (62)   | member+               |                                                                             |
| GET    | `/api/v1/marketing/campaigns/{campaign_id}`        | `read_campaign` (71)     | org member (any role) |                                                                             |
| PATCH  | `/api/v1/marketing/campaigns/{campaign_id}`        | `update_campaign` (78)   | member+               |                                                                             |
| DELETE | `/api/v1/marketing/campaigns/{campaign_id}`        | `delete_campaign` (91)   | admin+                |                                                                             |
| GET    | `/api/v1/marketing/content`                        | `list_content` (102)     | org member (any role) | Content; start/end filter by publication time, else scheduled time          |
| POST   | `/api/v1/marketing/content`                        | `create_content` (131)   | member+               |                                                                             |
| GET    | `/api/v1/marketing/content/{content_id}`           | `read_content` (140)     | org member (any role) |                                                                             |
| PATCH  | `/api/v1/marketing/content/{content_id}`           | `update_content` (147)   | member+               | Edit content; changing approved content returns it to draft                 |
| POST   | `/api/v1/marketing/content/{content_id}/submit`    | `submit_content` (165)   | member+               |                                                                             |
| POST   | `/api/v1/marketing/content/{content_id}/review`    | `review_content` (172)   | admin+                | Approve or send back content in review (admin); bound to the hash reviewed  |
| POST   | `/api/v1/marketing/content/{content_id}/schedule`  | `schedule_content` (188) | member+               | Put approved content on the calendar (null unschedules). Nothing is posted. |
| POST   | `/api/v1/marketing/content/{content_id}/published` | `record_published` (206) | member+               | Record that a person published the approved content                         |
| POST   | `/api/v1/marketing/content/{content_id}/cancel`    | `cancel_content` (224)   | member+               |                                                                             |
| DELETE | `/api/v1/marketing/content/{content_id}`           | `delete_content` (231)   | admin+                |                                                                             |
| POST   | `/api/v1/marketing/content/{content_id}/results`   | `add_result` (242)       | member+               | Record results for published content, with their source                     |
| DELETE | `/api/v1/marketing/results/{result_id}`            | `delete_result` (259)    | admin+                |                                                                             |

## operations (1)

Source: `apps/api/app/api/v1/routes/operations.py`

Table: API routes — operations (1)

| Method | Path                          | Handler (line)       | Access                | Summary                                                                  |
| ------ | ----------------------------- | -------------------- | --------------------- | ------------------------------------------------------------------------ |
| GET    | `/api/v1/operations/overview` | `read_overview` (19) | org member (any role) | Task, approval and workflow health, open backlog and rule-based findings |

## organizations (7)

Source: `apps/api/app/api/v1/routes/organizations.py`

Table: API routes — organizations (7)

| Method | Path                                               | Handler (line)             | Access                                                                  | Summary                                                                         |
| ------ | -------------------------------------------------- | -------------------------- | ----------------------------------------------------------------------- | ------------------------------------------------------------------------------- |
| POST   | `/api/v1/organizations`                            | `create_organization` (45) | signed in                                                               | Create an organization; the caller becomes its owner                            |
| GET    | `/api/v1/organizations`                            | `list_organizations` (60)  | signed in                                                               | Organizations the caller belongs to                                             |
| GET    | `/api/v1/organizations/{organization_id}`          | `read_organization` (71)   | member of the org in the path (`PathOrgDep`)                            |                                                                                 |
| PATCH  | `/api/v1/organizations/{organization_id}`          | `update_organization` (82) | member of the org in the path (`PathOrgDep`); admin+ checked in handler | Rename an organization (admin or owner)                                         |
| GET    | `/api/v1/organizations/{organization_id}/members`  | `list_members` (108)       | member of the org in the path (`PathOrgDep`)                            | Members of an organization                                                      |
| PATCH  | `/api/v1/organizations/{organization_id}/settings` | `update_settings` (121)    | member of the org in the path (`PathOrgDep`); admin+ checked in handler | Change the organization's policy: agent actions, approvals, two-factor (admin+) |
| GET    | `/api/v1/organizations/{organization_id}/usage`    | `read_usage` (161)         | member of the org in the path (`PathOrgDep`)                            | The organization's plan, its limits and current usage (counted from records)    |

## tasks (11)

Source: `apps/api/app/api/v1/routes/tasks.py`

Table: API routes — tasks (11)

| Method | Path                               | Handler (line)             | Access                | Summary                                                          |
| ------ | ---------------------------------- | -------------------------- | --------------------- | ---------------------------------------------------------------- |
| POST   | `/api/v1/tasks`                    | `create_task` (63)         | member+               | Submit a task (queued for the agent runtime)                     |
| GET    | `/api/v1/tasks`                    | `list_tasks` (89)          | org member (any role) |                                                                  |
| GET    | `/api/v1/tasks/stats`              | `read_task_stats` (103)    | org member (any role) | Task counts by status for the organization                       |
| GET    | `/api/v1/tasks/conversations`      | `list_conversations` (113) | org member (any role) | Recent conversations (a task and its follow-ups)                 |
| GET    | `/api/v1/tasks/{task_id}`          | `read_task` (127)          | org member (any role) |                                                                  |
| GET    | `/api/v1/tasks/{task_id}/timeline` | `read_timeline` (135)      | org member (any role) | Execution events in order; poll with after_seq for new ones      |
| POST   | `/api/v1/tasks/{task_id}/cancel`   | `cancel_task` (150)        | member+               | Cancel a queued task, or stop a running one before its next step |
| POST   | `/api/v1/tasks/{task_id}/retry`    | `retry_task` (162)         | member+               | Re-run a failed or cancelled task as a new task                  |
| GET    | `/api/v1/runs`                     | `list_runs` (184)          | org member (any role) |                                                                  |
| GET    | `/api/v1/runs/{run_id}`            | `read_run` (194)           | org member (any role) |                                                                  |
| GET    | `/api/v1/runs/{run_id}/events`     | `read_run_events` (199)    | org member (any role) |                                                                  |

## team (9)

Source: `apps/api/app/api/v1/routes/team.py`

Table: API routes — team (9)

| Method | Path                                                                  | Handler (line)             | Access                                                                  | Summary                                                                          |
| ------ | --------------------------------------------------------------------- | -------------------------- | ----------------------------------------------------------------------- | -------------------------------------------------------------------------------- |
| POST   | `/api/v1/organizations/{organization_id}/invitations`                 | `create_invitation` (42)   | member of the org in the path (`PathOrgDep`); admin+ checked in handler | Invite someone by email (the link is returned once)                              |
| GET    | `/api/v1/organizations/{organization_id}/invitations`                 | `list_invitations` (70)    | member of the org in the path (`PathOrgDep`)                            |                                                                                  |
| DELETE | `/api/v1/organizations/{organization_id}/invitations/{invitation_id}` | `revoke_invitation` (83)   | member of the org in the path (`PathOrgDep`); admin+ checked in handler |                                                                                  |
| PATCH  | `/api/v1/organizations/{organization_id}/members/{user_id}`           | `change_role` (100)        | member of the org in the path (`PathOrgDep`); admin+ checked in handler | Change a member's role                                                           |
| DELETE | `/api/v1/organizations/{organization_id}/members/{user_id}`           | `remove_member` (121)      | member of the org in the path (`PathOrgDep`); admin+ checked in handler | Remove a member (or leave, when removing yourself)                               |
| POST   | `/api/v1/invitations/preview`                                         | `preview_invitation` (138) | signed in                                                               | What an invitation link grants (requires sign-in)                                |
| POST   | `/api/v1/invitations/accept`                                          | `accept_invitation` (151)  | signed in                                                               |                                                                                  |
| GET    | `/api/v1/activity/stats`                                              | `activity_stats` (177)     | org member (any role)                                                   | Agent run statistics for the selected organization                               |
| GET    | `/api/v1/usage`                                                       | `usage` (191)              | org member (any role)                                                   | Model token usage and estimated cost (list prices) for the selected organization |

## users (1)

Source: `apps/api/app/api/v1/routes/users.py`

Table: API routes — users (1)

| Method | Path               | Handler (line) | Access    | Summary                                               |
| ------ | ------------------ | -------------- | --------- | ----------------------------------------------------- |
| GET    | `/api/v1/users/me` | `read_me` (11) | signed in | The signed-in user and their organization memberships |

## workflows (11)

Source: `apps/api/app/api/v1/routes/workflows.py`

Table: API routes — workflows (11)

| Method | Path                                         | Handler (line)          | Access                | Summary                                                                      |
| ------ | -------------------------------------------- | ----------------------- | --------------------- | ---------------------------------------------------------------------------- |
| GET    | `/api/v1/workflows`                          | `list_workflows` (52)   | org member (any role) |                                                                              |
| POST   | `/api/v1/workflows`                          | `create_workflow` (57)  | admin+                | Create a workflow (admins). Event triggers return their webhook URL once.    |
| GET    | `/api/v1/workflows/{workflow_id}`            | `read_workflow` (74)    | org member (any role) |                                                                              |
| PATCH  | `/api/v1/workflows/{workflow_id}`            | `update_workflow` (83)  | admin+                | Edit, pause or resume a workflow (admins). Changing steps bumps the version. |
| DELETE | `/api/v1/workflows/{workflow_id}`            | `delete_workflow` (102) | admin+                |                                                                              |
| POST   | `/api/v1/workflows/{workflow_id}/hook-token` | `rotate_hook` (114)     | admin+                | Replace the webhook URL (admins). The old URL stops working immediately.     |
| POST   | `/api/v1/workflows/{workflow_id}/runs`       | `start_run` (132)       | member+               | Run a workflow now, as you                                                   |
| GET    | `/api/v1/workflow-runs`                      | `list_runs` (158)       | org member (any role) |                                                                              |
| GET    | `/api/v1/workflow-runs/{run_id}`             | `read_run` (170)        | org member (any role) |                                                                              |
| POST   | `/api/v1/workflow-runs/{run_id}/cancel`      | `cancel_run` (182)      | member+               |                                                                              |
| POST   | `/api/v1/hooks/workflows/{token}`            | `workflow_hook` (193)   | public                | Inbound webhook: start an event-triggered workflow run                       |
