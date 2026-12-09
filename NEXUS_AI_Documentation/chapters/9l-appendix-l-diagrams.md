# Appendix L — Diagram Source Index

Every diagram in this book is drawn from editable source text (Mermaid) kept in `NEXUS_AI_Documentation/diagrams/src/` and rendered to SVG in `diagrams/svg/` by `tools/render_diagrams.mjs`. Files prefixed `repo-` are taken from the repository's own documentation (`docs/architecture/*.md`); files prefixed `new-` were drawn for this book from the code they cite. Screenshots are in `assets/screenshots/` and were captured from the locally running application with demo data on 2026-12-08; they were not edited beyond cropping.

Table: Diagram sources and where each appears

| Source file | Origin | Used in |
| --- | --- | --- |
| `new-agent-ecosystem.mmd` | Drawn for this book | 07-agent-ecosystem |
| `new-agent-lifecycle.mmd` | Drawn for this book | 07-agent-ecosystem |
| `new-approval-email-scenario.mmd` | Drawn for this book | 11-human-approval-governance |
| `new-bni-referral-flow.mmd` | Drawn for this book | 29-bni-applications |
| `new-case-study-follow-up.mmd` | Drawn for this book | 42-case-studies |
| `new-csv-import.mmd` | Drawn for this book | 17-finance-intelligence |
| `new-executive-briefing.mmd` | Drawn for this book | 20-executive-intelligence |
| `new-high-level-architecture.mmd` | Drawn for this book | 04-overall-architecture |
| `new-inbound-email-automation.mmd` | Drawn for this book | 42-case-studies |
| `new-integration-ecosystem.mmd` | Drawn for this book | 25-integration-architecture |
| `new-knowledge-pipeline.mmd` | Drawn for this book | 16-knowledge-intelligence |
| `new-marketing-content-states.mmd` | Drawn for this book | 18-marketing-intelligence |
| `new-permission-model.mmd` | Drawn for this book | 07-agent-ecosystem |
| `new-proposed-deployment.mmd` | Drawn for this book | 34-production-deployment |
| `new-provider-router.mmd` | Drawn for this book | 09-ai-provider-integration |
| `new-request-pipeline.mmd` | Drawn for this book | 04-overall-architecture |
| `new-roadmap.mmd` | Drawn for this book | 41-future-roadmap |
| `new-scheduled-briefing.mmd` | Drawn for this book | 42-case-studies |
| `new-security-layers.mmd` | Drawn for this book | 04-overall-architecture |
| `new-supervisor-delegation.mmd` | Drawn for this book | 08-supervisor-orchestration |
| `new-threat-model.mmd` | Drawn for this book | 24-threat-analysis |
| `new-traditional-vs-nexus.mmd` | Drawn for this book | 03-nexus-ai-vision |
| `repo-data-model-agents-tasks-and-runs.mmd` | Repository docs | 22-database-architecture |
| `repo-data-model-crm-and-knowledge.mmd` | Repository docs | 22-database-architecture |
| `repo-data-model-finance.mmd` | Repository docs | 22-database-architecture |
| `repo-data-model-governance.mmd` | Repository docs | 22-database-architecture |
| `repo-data-model-identity-and-tenancy.mmd` | Repository docs | 22-database-architecture |
| `repo-data-model-integrations.mmd` | Repository docs | 22-database-architecture |
| `repo-data-model-marketing-and-executive.mmd` | Repository docs | 22-database-architecture |
| `repo-data-model-overview.mmd` | Repository docs | 22-database-architecture |
| `repo-database-roles.mmd` | Repository docs | 22-database-architecture |
| `repo-flows-approval-gateway-2.mmd` | Repository docs | 11-human-approval-governance |
| `repo-flows-approval-gateway.mmd` | Repository docs | 11-human-approval-governance |
| `repo-flows-connecting-an-integration-oauth.mmd` | Repository docs | 25-integration-architecture |
| `repo-flows-exchange-rate-conversion.mmd` | Repository docs | 17-finance-intelligence |
| `repo-flows-hubspot-and-quickbooks-imports.mmd` | Repository docs | 25-integration-architecture |
| `repo-flows-plan-limit-check.mmd` | Repository docs | 21-enterprise-administration |
| `repo-flows-running-a-task.mmd` | Repository docs | 10-agent-execution-lifecycle |
| `repo-flows-sign-in-with-two-factor.mmd` | Repository docs | 23-security-architecture |
| `repo-flows-task-lifecycle.mmd` | Repository docs | 10-agent-execution-lifecycle |
| `repo-flows-tool-policy-decision.mmd` | Repository docs | 10-agent-execution-lifecycle |
| `repo-flows-workflow-runs.mmd` | Repository docs | 12-workflow-automation |
| `repo-overview-ai-layer.mmd` | Repository docs | 04-overall-architecture |
| `repo-overview-background-worker.mmd` | Repository docs | 04-overall-architecture |
| `repo-overview-deployment.mmd` | Repository docs | 04-overall-architecture |
| `repo-overview-modules.mmd` | Repository docs | 05-code-organization |
| `repo-overview-shape-a-modular-monolith-plus-workers.mmd` | Repository docs | 04-overall-architecture |
| `repo-overview-system-context.mmd` | Repository docs | 04-overall-architecture |
| `repo-overview-tenant-isolation.mmd` | Repository docs | 04-overall-architecture |
| `repo-overview-web-app.mmd` | Repository docs | 04-overall-architecture |
| `repo-root-nexus-ai.mmd` | Repository docs | 01-executive-summary |
| `repo-setup-4-run-the-apps.mmd` | Repository docs | 33-development-testing |

Table: Screenshots and where each appears

| File | Used in |
| --- | --- |
| `10-3-activity.png` | 13-command-center |
| `11-4-approvals.png` | 11-human-approval-governance |
| `12-3-workflows.png` | 12-workflow-automation |
| `13-1-dashboard.png` | 13-command-center |
| `13-2-command-center.png` | 13-command-center |
| `13-3-tasks.png` | 13-command-center |
| `14-1-sales.png` | 14-crm-sales |
| `15-1-customers.png` | 15-customer-intelligence |
| `16-1-knowledge-documents.png` | 16-knowledge-intelligence |
| `16-2-knowledge-search.png` | 16-knowledge-intelligence |
| `17-1-finance.png` | 17-finance-intelligence |
| `18-1-marketing.png` | 18-marketing-intelligence |
| `19-1-operations.png` | 19-operations-intelligence |
| `20-1-executive.png` | 20-executive-intelligence |
| `21-1-members.png` | 21-enterprise-administration |
| `21-1b-roles.png` | 21-enterprise-administration |
| `21-2-organization.png` | 21-enterprise-administration |
| `21-3-preferences.png` | 21-enterprise-administration |
| `21-4-audit-log.png` | 21-enterprise-administration |
| `21-5-plan-usage.png` | 21-enterprise-administration |
| `23-4-sign-in.png` | 23-security-architecture |
| `25-3-integrations.png` | 25-integration-architecture |
| `25-3b-marketplace.png` | 25-integration-architecture |
| `28-research-placeholder.png` | 13-command-center |
| `7-6-agent-studio.png` | 07-agent-ecosystem |
| `7-7-agents.png` | 07-agent-ecosystem |
