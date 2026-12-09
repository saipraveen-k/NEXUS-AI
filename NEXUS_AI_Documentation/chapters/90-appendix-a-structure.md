# Appendix A — Project Structure

This appendix lists every file under version control in the NEXUS AI repository, grouped by directory. It excludes the documentation folders, dependency folders (`node_modules`, virtual environments), build output and git-ignored files such as `.env`, whose contents were never read for this book.

> **Internal evidence.** Generated with `git ls-files` on 2026-12-09. HEAD is `08321a3 2026-12-09 11:03:59 +0530 Add research notes on SMB AI adoption and tool sprawl statistics for the "Business Problem" chapter`. There are 489 application and configuration files in 100 directories. The application source described in this book matches commit `191d821`; later commits changed only documentation.

## Top-level layout

Table: Top-level directories and their purpose

| Directory | Purpose | Files |
| --- | --- | --- |
| `apps/api/` | FastAPI service, background worker, migrations and Python tests | 222 |
| `apps/web/` | Next.js web application and its Vitest tests | 201 |
| `packages/shared-types/` | Zod schemas and TypeScript types shared by the web app | 31 |
| `packages/agent-contracts/` | Placeholder (README only) | 1 |
| `services/agent-runtime/` | Placeholder (README only); the runtime lives in `apps/api/app/runtime` | 1 |
| `services/workers/` | Placeholder (README only); the worker lives in `apps/api/app/worker.py` | 1 |
| `docs/` | Repository documentation: architecture, API, security, operations, development | 9 |
| `database/` | Database notes (README) | 1 |
| `infrastructure/` | Infrastructure notes (README); nothing is deployed | 1 |
| `scripts/` | Backup, restore, backup drill and verification shell scripts | 5 |
| `.github/` | Continuous-integration workflow | 1 |
| `NEXUS_AI_Documentation/` | This book: chapters, research, diagrams, screenshots, build tools | 51 |
| `NEXUS_AI_Documentation_Source/` | Audit sources prepared on 2026-12-08 | 19 |

## Files by directory

Table: Version-controlled files by directory

| Directory | Files |
| --- | --- |
| `(repository root)` | `.dockerignore`, `.editorconfig`, `.env.example`, `.gitattributes`, `.gitignore`, `.prettierignore`, `.prettierrc.json`, `CHECKLIST.md`, `README.md`, `docker-compose.yml`, `package.json`, `pnpm-lock.yaml`, `pnpm-workspace.yaml`, `turbo.json` |
| `.claude` | `launch.json` |
| `.github/workflows` | `ci.yml` |
| `apps/api` | `.dockerignore`, `.python-version`, `Dockerfile`, `README.md`, `alembic.ini`, `package.json`, `pyproject.toml`, `uv.lock` |
| `apps/api/app` | `__init__.py`, `cli.py`, `main.py`, `worker.py` |
| `apps/api/app/agents` | `__init__.py`, `industry.py`, `service.py`, `templates.py` |
| `apps/api/app/ai` | `__init__.py`, `anthropic_provider.py`, `catalog.py`, `openai_compat_provider.py`, `prompts.py`, `provider.py`, `router.py` |
| `apps/api/app/api` | `__init__.py`, `deps.py` |
| `apps/api/app/api/v1` | `__init__.py`, `router.py` |
| `apps/api/app/api/v1/routes` | `__init__.py`, `agents.py`, `ai.py`, `approvals.py`, `audit_logs.py`, `auth.py`, `connections.py`, `crm.py`, `executive.py`, `finance.py`, `health.py`, `integrations.py`, `knowledge.py`, `marketing.py`, `operations.py`, `organizations.py`, `tasks.py`, `team.py`, `users.py`, `workflows.py` |
| `apps/api/app/core` | `__init__.py`, `config.py`, `cookies.py`, `crypto.py`, `errors.py`, `eventloop.py`, `fx.py`, `logging.py`, `mailer.py`, `middleware.py`, `money.py`, `plans.py`, `rate_limit.py`, `security.py`, `totp.py` |
| `apps/api/app/db` | `__init__.py`, `base.py`, `redis.py`, `session.py` |
| `apps/api/app/integrations` | `__init__.py`, `catalog.py`, `oauth.py`, `webhooks.py` |
| `apps/api/app/models` | `__init__.py`, `agent.py`, `audit_log.py`, `auth_session.py`, `crm.py`, `executive.py`, `finance.py`, `governance.py`, `integration.py`, `invitation.py`, `knowledge.py`, `marketing.py`, `organization.py`, `task.py`, `user.py`, `workflow.py` |
| `apps/api/app/runtime` | `__init__.py`, `engine.py`, `executor.py`, `inbound.py`, `recorder.py`, `workflows.py` |
| `apps/api/app/schemas` | `__init__.py`, `agents.py`, `approvals.py`, `audit.py`, `auth.py`, `crm.py`, `errors.py`, `executive.py`, `finance.py`, `health.py`, `industry.py`, `knowledge.py`, `marketing.py`, `operations.py`, `organizations.py`, `plans.py`, `sync_schedules.py`, `tasks.py`, `team.py`, `users.py`, `workflows.py` |
| `apps/api/app/services` | `__init__.py`, `approvals.py`, `audit.py`, `audit_logs.py`, `auth.py`, `crm.py`, `docx_text.py`, `executive.py`, `finance.py`, `health.py`, `imports.py`, `industry.py`, `insights.py`, `integrations.py`, `knowledge.py`, `marketing.py`, `memberships.py`, `operations.py`, `organizations.py`, `pdf_text.py`, `plans.py`, `sync_schedules.py`, `tasks.py`, `team.py`, `users.py`, `workflows.py` |
| `apps/api/app/tools` | `__init__.py`, `builtin.py`, `business.py`, `executive.py`, `finance.py`, `google.py`, `marketing.py`, `microsoft.py`, `operations.py`, `policy.py`, `registry.py`, `slack.py` |
| `apps/api/migrations` | `env.py`, `script.py.mako` |
| `apps/api/migrations/versions` | `20261201_0001_enable_extensions.py`, `20261202_0002_identity_and_tenancy.py`, `20261202_0003_agent_registry.py`, `20261202_0004_task_execution.py`, `20261202_0005_approval_gateway.py`, `20261202_0006_invitations.py`, `20261202_0007_workflows.py`, `20261204_0008_crm_and_knowledge.py`, `20261205_0009_finance.py`, `20261206_0010_marketing.py`, `20261207_0011_executive.py`, `20261208_0012_integration_connections.py`, `20261209_0013_crm_accounting_import.py`, `20261210_0014_microsoft_365.py`, `20261211_0015_email_verification_password_reset.py`, `20261212_0016_inbound_triggers.py`, `20261213_0017_two_factor.py`, `20261214_0018_plans.py`, `20261215_0019_exchange_rates.py`, `20261216_0020_sync_schedules.py` |
| `apps/api/tests` | `__init__.py`, `conftest.py`, `pdf_builder.py` |
| `apps/api/tests/integration` | `__init__.py`, `helpers.py`, `test_account.py`, `test_admin_tools.py`, `test_agents.py`, `test_approvals.py`, `test_auth.py`, `test_connections.py`, `test_crm_knowledge.py`, `test_exchange_rates.py`, `test_executive.py`, `test_finance.py`, `test_hardening.py`, `test_imports.py`, `test_inbound_triggers.py`, `test_industry_packs.py`, `test_infrastructure.py`, `test_marketing.py`, `test_mfa.py`, `test_microsoft.py`, `test_operations.py`, `test_plans.py`, `test_runtime.py`, `test_sync_schedules.py`, `test_team.py`, `test_tenancy.py`, `test_workflows.py` |
| `apps/api/tests/unit` | `__init__.py`, `test_agents_and_tools.py`, `test_ai_provider.py`, `test_docx_text.py`, `test_errors_and_middleware.py`, `test_executive_rules.py`, `test_finance_calc.py`, `test_fx.py`, `test_gemini_provider.py`, `test_google_text.py`, `test_governance.py`, `test_health.py`, `test_industry_packs.py`, `test_knowledge_text.py`, `test_marketing_calc.py`, `test_operations_rules.py`, `test_pdf_text.py`, `test_security.py`, `test_totp.py` |
| `apps/web` | `Dockerfile`, `eslint.config.mjs`, `next.config.ts`, `package.json`, `postcss.config.mjs`, `tsconfig.json`, `vitest.config.ts` |
| `apps/web/src` | `proxy.ts` |
| `apps/web/src/app` | `globals.css`, `layout.tsx`, `not-found.tsx` |
| `apps/web/src/app/(account)` | `layout.tsx` |
| `apps/web/src/app/(account)/verify-email` | `page.tsx` |
| `apps/web/src/app/(app)` | `error.tsx`, `layout.tsx`, `page.tsx` |
| `apps/web/src/app/(app)/activity` | `page.tsx` |
| `apps/web/src/app/(app)/agents` | `page.tsx` |
| `apps/web/src/app/(app)/agents/[agentId]` | `page.tsx` |
| `apps/web/src/app/(app)/approvals` | `page.tsx` |
| `apps/web/src/app/(app)/audit-logs` | `page.tsx` |
| `apps/web/src/app/(app)/command-center` | `page.tsx` |
| `apps/web/src/app/(app)/integrations` | `page.tsx` |
| `apps/web/src/app/(app)/integrations/marketplace` | `page.tsx` |
| `apps/web/src/app/(app)/intelligence/customers` | `page.tsx` |
| `apps/web/src/app/(app)/intelligence/executive` | `page.tsx` |
| `apps/web/src/app/(app)/intelligence/finance` | `page.tsx` |
| `apps/web/src/app/(app)/intelligence/marketing` | `page.tsx` |
| `apps/web/src/app/(app)/intelligence/operations` | `page.tsx` |
| `apps/web/src/app/(app)/intelligence/sales` | `page.tsx` |
| `apps/web/src/app/(app)/knowledge` | `page.tsx` |
| `apps/web/src/app/(app)/knowledge/documents` | `page.tsx` |
| `apps/web/src/app/(app)/preferences` | `page.tsx` |
| `apps/web/src/app/(app)/research` | `page.tsx` |
| `apps/web/src/app/(app)/settings/billing` | `page.tsx` |
| `apps/web/src/app/(app)/settings/members` | `page.tsx` |
| `apps/web/src/app/(app)/settings/organization` | `page.tsx` |
| `apps/web/src/app/(app)/settings/roles` | `page.tsx` |
| `apps/web/src/app/(app)/tasks` | `page.tsx` |
| `apps/web/src/app/(app)/workflows` | `page.tsx` |
| `apps/web/src/app/(auth)` | `layout.tsx` |
| `apps/web/src/app/(auth)/forgot-password` | `page.tsx` |
| `apps/web/src/app/(auth)/reset-password` | `page.tsx` |
| `apps/web/src/app/(auth)/sign-in` | `page.tsx` |
| `apps/web/src/app/(auth)/sign-up` | `page.tsx` |
| `apps/web/src/app/(onboarding)/invite/[token]` | `page.tsx` |
| `apps/web/src/app/(onboarding)/onboarding` | `page.tsx` |
| `apps/web/src/app/api/v1/[...path]` | `route.ts` |
| `apps/web/src/components/agents` | `agent-config-form.tsx`, `agent-studio.tsx`, `agent-test-panel.tsx`, `agents-view.tsx`, `agents.test.tsx`, `ai-connection.tsx`, `industry-packs.tsx` |
| `apps/web/src/components/approvals` | `approval-card.test.tsx`, `approval-card.tsx`, `approvals-view.tsx` |
| `apps/web/src/components/auth` | `account.test.tsx`, `change-password-form.tsx`, `forgot-password-form.tsx`, `reset-password-form.tsx`, `sign-in-form.test.tsx`, `sign-in-form.tsx`, `sign-up-form.tsx`, `signed-in-devices.test.tsx`, `signed-in-devices.tsx`, `two-factor-required-banner.tsx`, `two-factor-required.test.tsx`, `two-factor-settings.tsx`, `two-factor.test.tsx`, `use-auth-options.ts`, `verification-banner.tsx`, `verify-email.tsx` |
| `apps/web/src/components/crm` | `contact-detail.tsx`, `contact-form.tsx`, `contacts-table.tsx`, `crm.test.tsx`, `customers-view.tsx`, `deal-form.tsx`, `referral-form.tsx`, `sales-view.tsx`, `shared.tsx` |
| `apps/web/src/components/dashboard` | `active-agents-tile.tsx`, `metric-tile.tsx`, `pending-approvals.tsx`, `platform-status.test.tsx`, `platform-status.tsx`, `setup-checklist.tsx`, `task-composer.tsx`, `task-count-tiles.tsx` |
| `apps/web/src/components/executive` | `executive-view.tsx`, `executive.test.tsx` |
| `apps/web/src/components/finance` | `budgets-tab.tsx`, `exchange-rates.tsx`, `finance-view.tsx`, `finance.test.tsx`, `invoices-tab.tsx`, `shared.tsx`, `transactions-tab.tsx` |
| `apps/web/src/components/insights` | `activity-view.tsx`, `daily-bars.tsx`, `usage-view.tsx` |
| `apps/web/src/components/integrations` | `import-runs.tsx`, `import-schedule.test.tsx`, `integrations-view.tsx`, `oauth-connections.test.tsx`, `oauth-connections.tsx` |
| `apps/web/src/components/knowledge` | `documents-view.tsx`, `knowledge-search.tsx`, `knowledge.test.tsx` |
| `apps/web/src/components/marketing` | `calendar-tab.tsx`, `campaigns-tab.tsx`, `content-tab.tsx`, `marketing-view.tsx`, `marketing.test.tsx`, `shared.tsx` |
| `apps/web/src/components/modules` | `action-policy-card.tsx`, `audit-log-view.tsx`, `members-view.tsx`, `module-page.test.tsx`, `module-page.tsx`, `org-views.test.tsx`, `organization-settings-view.tsx`, `page-header.tsx`, `plan-usage-card.test.tsx`, `plan-usage-card.tsx`, `role-badge.tsx`, `roles-matrix.tsx`, `theme-selector.test.tsx`, `theme-selector.tsx` |
| `apps/web/src/components/onboarding` | `accept-invitation.tsx`, `create-organization-form.tsx` |
| `apps/web/src/components/operations` | `operations-view.tsx`, `operations.test.tsx` |
| `apps/web/src/components/providers` | `providers.tsx`, `session-provider.tsx` |
| `apps/web/src/components/shell` | `app-shell.tsx`, `brand.tsx`, `command-palette.tsx`, `mobile-nav.tsx`, `org-switcher.tsx`, `sidebar-cookie.ts`, `sidebar-nav.tsx`, `sidebar.tsx`, `topbar.tsx`, `user-menu.tsx` |
| `apps/web/src/components/tasks` | `command-center.tsx`, `task-composer-form.tsx`, `task-response.tsx`, `task-status-badge.tsx`, `task-timeline.tsx`, `tasks-view.tsx`, `tasks.test.tsx` |
| `apps/web/src/components/ui` | `badge.tsx`, `button.tsx`, `card.tsx`, `dialog.tsx`, `dropdown-menu.tsx`, `empty-state.tsx`, `field.tsx`, `input.tsx`, `kbd.tsx`, `popover.tsx`, `select.tsx`, `skeleton.tsx`, `status-dot.tsx`, `tabs.tsx`, `textarea.tsx`, `tooltip.tsx` |
| `apps/web/src/components/workflows` | `workflow-editor.tsx`, `workflow-run-detail.tsx`, `workflows-view.tsx`, `workflows.test.tsx` |
| `apps/web/src/config` | `navigation.test.ts`, `navigation.ts` |
| `apps/web/src/hooks` | `use-agents.ts`, `use-approvals.ts`, `use-crm.ts`, `use-executive.ts`, `use-finance.ts`, `use-is-client.ts`, `use-knowledge.ts`, `use-marketing.ts`, `use-media-query.ts`, `use-operations.ts`, `use-platform-health.ts`, `use-platform-modifier.ts`, `use-tasks.ts`, `use-team.ts`, `use-workflows.ts` |
| `apps/web/src/lib` | `agent-icons.tsx`, `format.ts`, `safe-redirect.test.ts`, `safe-redirect.ts`, `utils.ts` |
| `apps/web/src/lib/api` | `client.test.ts`, `client.ts`, `config.ts`, `server.ts` |
| `apps/web/src/test` | `setup.ts` |
| `database` | `README.md` |
| `docs` | `README.md` |
| `docs/api` | `README.md` |
| `docs/architecture` | `data-model.md`, `flows.md`, `overview.md`, `roadmap.md` |
| `docs/development` | `setup.md` |
| `docs/operations` | `backup-and-restore.md` |
| `docs/security` | `README.md` |
| `infrastructure` | `README.md` |
| `packages/agent-contracts` | `README.md` |
| `packages/shared-types` | `package.json`, `tsconfig.json` |
| `packages/shared-types/src` | `agents.ts`, `auth.test.ts`, `auth.ts`, `crm.test.ts`, `crm.ts`, `errors.ts`, `executive.test.ts`, `executive.ts`, `finance.test.ts`, `finance.ts`, `governance.test.ts`, `governance.ts`, `health.test.ts`, `health.ts`, `index.ts`, `industry.test.ts`, `industry.ts`, `knowledge.ts`, `marketing.test.ts`, `marketing.ts`, `operations.test.ts`, `operations.ts`, `organizations.ts`, `plans.test.ts`, `plans.ts`, `tasks.ts`, `team.ts`, `workflows.test.ts`, `workflows.ts` |
| `scripts` | `backup-drill.sh`, `backup.sh`, `restore.sh`, `verify.sh` |
| `scripts/lib` | `pg.sh` |
| `services/agent-runtime` | `README.md` |
| `services/workers` | `README.md` |
