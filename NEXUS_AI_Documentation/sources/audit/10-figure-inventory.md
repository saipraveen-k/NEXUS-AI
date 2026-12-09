# Figure inventory

Prepared 2026-12-08. Every figure planned for the book and the Architecture Atlas, with what it
is drawn from and whether it can be produced honestly now.

**Types**

| Icon | Type                  | Rule                                                                                                                                                                      |
| ---- | --------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 📷   | Real screenshot       | Captured from the locally running app. Data comes from the demo organization ("Workflow Demo Co") and is labelled as demo data in the caption. No editing beyond cropping |
| 🧭   | Diagram from code     | Mermaid or hand-drawn vector, drawn only from the cited code or database; caption cites the source files                                                                  |
| 🎨   | Original illustration | Abstract concept art (cover, dividers, concepts). Never shows invented product screens                                                                                    |
| 📊   | Chart from real data  | Plotted from audit data (counts, test results, token usage)                                                                                                               |
| 🔷   | Illustrative sequence | A flow that can't be run here (needs credentials). Drawn as a diagram, captioned "Illustrative — not captured from a live run"                                            |

**Producible now** means it can be made today without inventing anything. "Blocked" names what's
missing.

## Front matter and Part I

| Fig. | Title                                                 | Type | Source of truth                                  | Producible now |
| ---- | ----------------------------------------------------- | ---- | ------------------------------------------------ | -------------- |
| 0.1  | Cover artwork: an abstract business operating system  | 🎨   | Brand direction (midnight navy, violet)          | Yes            |
| 1.1  | NEXUS AI at a glance: people, agents, approvals, data | 🧭   | `README.md` principles, F-13–F-41                | Yes            |
| 1.2  | Implementation status by area                         | 📊   | `01-feature-inventory.md` summary table          | Yes            |
| 2.1  | Disconnected business tools (problem map)             | 🎨   | Conceptual                                       | Yes            |
| 3.1  | Traditional vs AI-assisted vs NEXUS AI operations     | 🧭   | Conceptual comparison; NEXUS AI column from code | Yes            |

## Part II — Architecture

| Fig. | Title                                                     | Type | Source of truth                                                                         | Producible now |
| ---- | --------------------------------------------------------- | ---- | --------------------------------------------------------------------------------------- | -------------- |
| 4.1  | High-level system architecture                            | 🧭   | `docker-compose.yml`, `apps/web/src/app/api/v1/[...path]/route.ts`, `ai/router.py`      | Yes            |
| 4.2  | Component architecture (API modules, runtime, worker)     | 🧭   | `apps/api/app/*` packages                                                               | Yes            |
| 4.3  | Browser → web proxy → API request path                    | 🧭   | proxy route, `core/middleware.py`, `api/deps.py`                                        | Yes            |
| 4.4  | Backend module map (19 route modules → services → models) | 🧭   | `02-api-routes.md`                                                                      | Yes            |
| 4.5  | Data layer: PostgreSQL roles, RLS, Redis uses             | 🧭   | `db/session.py`, `core/rate_limit.py`                                                   | Yes            |
| 4.6  | AI integration: router, Claude, Gemini, tools             | 🧭   | `ai/router.py`, `anthropic_provider.py`, `openai_compat_provider.py`                    | Yes            |
| 4.7  | Worker: claim, lease, reap, schedules, inbound polling    | 🧭   | `worker.py`, `runtime/workflows.py`, `runtime/inbound.py`, `services/sync_schedules.py` | Yes            |
| 4.8  | Security architecture overview                            | 🧭   | `06-security-controls.md`                                                               | Yes            |
| 5.1  | Repository map (with placeholders marked)                 | 🧭   | git file list                                                                           | Yes            |

## Part III — Agents

| Fig. | Title                                                   | Type | Source of truth                                                    | Producible now |
| ---- | ------------------------------------------------------- | ---- | ------------------------------------------------------------------ | -------------- |
| 6.1  | Chatbot vs tool-using agent                             | 🧭   | Conceptual + `runtime/engine.py`                                   | Yes            |
| 7.1  | Agent ecosystem: ten templates on one runtime           | 🧭   | `agents/templates.py`                                              | Yes            |
| 7.2  | Agent × tool matrix (heat map by action level)          | 📊   | `04b-tool-registry.md`                                             | Yes            |
| 7.3  | Agent execution sequence                                | 🧭   | `runtime/engine.py` `_loop`                                        | Yes            |
| 7.4  | Agent version lifecycle (create → version n → test)     | 🧭   | `agents/service.py`, `agent_versions`                              | Yes            |
| 7.5  | Agent permission model (allowlist + level + org policy) | 🧭   | `tools/policy.py`                                                  | Yes            |
| 7.6  | Agent Studio                                            | 📷   | `/agents/[agentId]`                                                | Yes            |
| 7.7  | Agents page with the AI providers card                  | 📷   | `/agents`                                                          | Yes            |
| 8.1  | Supervisor delegation sequence                          | 🧭   | `engine.py` `_delegate`; `test_supervisor_delegates_to_specialist` | Yes            |
| 8.2  | Delegation depth rule                                   | 🧭   | `engine.py` line 288                                               | Yes            |
| 9.1  | Provider request lifecycle (Claude and Gemini)          | 🧭   | both provider files                                                | Yes            |
| 9.2  | Tool-call translation, Anthropic blocks ↔ OpenAI format | 🧭   | `to_openai_messages`, `to_result`                                  | Yes            |

## Part IV — Execution, approvals, workflows

| Fig. | Title                                                                                  | Type | Source of truth                                               | Producible now                                                  |
| ---- | -------------------------------------------------------------------------------------- | ---- | ------------------------------------------------------------- | --------------------------------------------------------------- |
| 10.1 | Twelve-step execution lifecycle                                                        | 🧭   | `routes/tasks.py` → `worker.py` → `executor.py` → `engine.py` | Yes                                                             |
| 10.2 | Task and run state machines                                                            | 🧭   | enums `task_status`, `run_status`                             | Yes                                                             |
| 10.3 | Live run timeline (Command Center)                                                     | 📷   | `/command-center` with a real task                            | Yes                                                             |
| 11.1 | Action levels and policy decisions                                                     | 🧭   | `tools/policy.py`                                             | Yes                                                             |
| 11.2 | Approval lifecycle (pending → approved/rejected/expired → executing → executed/failed) | 🧭   | enum `approval_status`, `services/approvals.py`               | Yes                                                             |
| 11.3 | Payload-hash binding                                                                   | 🧭   | `payload_hash`, `approve_and_execute`                         | Yes                                                             |
| 11.4 | Approvals inbox with the real pending draft                                            | 📷   | `/approvals` (approval `7156b948…`, 2026-12-08)               | Yes                                                             |
| 11.5 | Email approval → Gmail send                                                            | 🔷   | `tools/google.py`                                             | Illustrative only. Blocked for a real capture: Google OAuth app |
| 11.6 | Slack post approval                                                                    | 🔷   | `tools/slack.py`                                              | Illustrative only. Blocked: Slack app                           |
| 11.7 | Calendar event approval                                                                | 🔷   | `tools/google.py`, `tools/microsoft.py`                       | Illustrative only. Blocked: OAuth app                           |
| 12.1 | Workflow triggers (5 types)                                                            | 🧭   | enum `workflow_trigger`                                       | Yes                                                             |
| 12.2 | Multi-step run with a condition                                                        | 🧭   | `runtime/workflows.py`                                        | Yes                                                             |
| 12.3 | Workflows page and run history                                                         | 📷   | `/workflows` with the real 2026-12-08 run                     | Yes                                                             |

## Part V — Business modules (screenshots use demo data)

| Fig. | Title                                   | Type    | Page                                           | Producible now                                          |
| ---- | --------------------------------------- | ------- | ---------------------------------------------- | ------------------------------------------------------- |
| 13.1 | Overview dashboard                      | 📷      | `/`                                            | Yes                                                     |
| 13.2 | AI Command Center                       | 📷      | `/command-center`                              | Yes                                                     |
| 13.3 | Tasks and conversations                 | 📷      | `/tasks`                                       | Yes                                                     |
| 14.1 | Sales Intelligence: pipeline            | 📷      | `/intelligence/sales`                          | Yes (small demo dataset)                                |
| 14.2 | Referrals and partner summary           | 📷      | `/intelligence/sales`                          | Yes                                                     |
| 14.3 | CRM data model excerpt                  | 🧭      | `03-database.md`                               | Yes                                                     |
| 15.1 | Customer Intelligence                   | 📷      | `/intelligence/customers`                      | Yes                                                     |
| 16.1 | Knowledge documents                     | 📷      | `/knowledge/documents`                         | Yes; add a demo document first                          |
| 16.2 | Knowledge search with citations         | 📷      | `/knowledge`                                   | Yes; needs a demo document                              |
| 17.1 | Finance Intelligence                    | 📷      | `/intelligence/finance`                        | Yes                                                     |
| 17.2 | Exact-money calculation flow            | 🧭      | `core/money.py`, `core/fx.py`                  | Yes                                                     |
| 17.3 | CSV import preview                      | 📷      | `/intelligence/finance`                        | Yes; needs a demo CSV                                   |
| 18.1 | Marketing calendar and content review   | 📷      | `/intelligence/marketing`                      | Yes                                                     |
| 18.2 | Content review lifecycle (hash-bound)   | 🧭      | enum `content_status`, `services/marketing.py` | Yes                                                     |
| 19.1 | Operations Intelligence                 | 📷      | `/intelligence/operations`                     | Yes                                                     |
| 20.1 | Executive Intelligence overview         | 📷      | `/intelligence/executive`                      | Yes                                                     |
| 20.2 | Briefing from a hashed snapshot         | 🧭 / 📷 | `services/executive.py`                        | Diagram yes. Screenshot: run a briefing on Gemini first |
| 21.1 | Members and roles                       | 📷      | `/settings/members`, `/settings/roles`         | Yes                                                     |
| 21.2 | Organization settings and action policy | 📷      | `/settings/organization`                       | Yes                                                     |
| 21.3 | Two-factor setup                        | 📷      | `/preferences`                                 | Yes. Hide the QR code and secret                        |
| 21.4 | Audit log                               | 📷      | `/audit-logs`                                  | Yes                                                     |
| 21.5 | Plan & Usage page                       | 📷      | `/settings/billing`                            | Yes; caption notes billing is planned                   |

## Part VI–VIII — Data, security, integrations

| Fig.      | Title                                                                                                         | Type | Source of truth                                | Producible now                           |
| --------- | ------------------------------------------------------------------------------------------------------------- | ---- | ---------------------------------------------- | ---------------------------------------- |
| 22.1      | Complete ER diagram (39 tables)                                                                               | 🧭   | live schema (`information_schema`, FKs)        | Yes (generated from the database)        |
| 22.2–22.9 | Module ER diagrams: auth, agents, tasks, approvals, workflows, CRM, finance, marketing/knowledge/integrations | 🧭   | live schema; `docs/architecture/data-model.md` | Yes                                      |
| 22.10     | Migration timeline 0001–0020 (by number, not date)                                                            | 🧭   | `03-database.md` (D-11)                        | Yes                                      |
| 23.1      | Tenant isolation: roles, `SET LOCAL ROLE`, policies                                                           | 🧭   | `db/session.py`                                | Yes                                      |
| 23.2      | Authentication flow (sign-in, MFA, refresh rotation)                                                          | 🧭   | `services/auth.py`                             | Yes                                      |
| 23.3      | System vs tenant sessions                                                                                     | 🧭   | S-14                                           | Yes                                      |
| 23.4      | Sign-in page                                                                                                  | 📷   | `/sign-in`                                     | Yes                                      |
| 24.1      | Threat model (12 threats → controls)                                                                          | 🧭   | `06-security-controls.md`                      | Yes                                      |
| 25.1      | Integration ecosystem with status colours                                                                     | 🧭   | `integrations/catalog.py`                      | Yes                                      |
| 25.2      | OAuth + PKCE + single-use state sequence                                                                      | 🧭   | `integrations/oauth.py`                        | Yes                                      |
| 25.3      | Connected Apps page (not-connected state)                                                                     | 📷   | `/integrations`                                | Yes. Connected state blocked: OAuth apps |
| 25.4      | Inbound trigger polling                                                                                       | 🧭   | `runtime/inbound.py`                           | Yes                                      |

## Part IX–XIV

| Fig.      | Title                                                         | Type | Source of truth                      | Producible now             |
| --------- | ------------------------------------------------------------- | ---- | ------------------------------------ | -------------------------- |
| 26.1      | Innovation classification matrix                              | 🧭   | Ch. 26 analysis                      | After Phase C research     |
| 27.1      | Platform comparison matrix (table)                            | 📊   | Cited competitor sources             | Blocked: Phase C research  |
| 28.1      | Research opportunity map                                      | 🧭   | Ch. 28                               | Yes                        |
| 29.1      | BNI referral flow (implemented vs proposed)                   | 🧭   | `referrals`, `crm.referral_summary`  | Yes                        |
| 30.1–30.4 | Industry pack workflows (4 real packs)                        | 🧭   | `agents/industry.py`                 | Yes                        |
| 30.5+     | Other industries                                              | 🔷   | Proposals only                       | Yes, labelled as proposals |
| E2E.1     | End-to-end: research → CRM → draft → approval (verified part) | 🧭   | 2026-12-08 runs                      | Yes                        |
| E2E.2     | Approved email sent through Gmail                             | 🔷   | `tools/google.py`                    | Illustrative only          |
| 32.1      | API map (164 routes by module and access)                     | 📊   | `02-api-routes.md`                   | Yes                        |
| 33.1      | Test evidence (341 / 152 / 43, by area)                       | 📊   | `07-tests.md`                        | Yes                        |
| 34.1      | Proposed production deployment                                | 🧭   | `infrastructure/README.md` (planned) | Yes, labelled "proposed"   |
| 34.2      | CI/CD flow                                                    | 🧭   | `.github/workflows/ci.yml`           | Yes                        |
| 34.3      | Environment separation                                        | 🧭   | `core/config.py` environment rules   | Yes                        |
| 35.1      | Worker leases and recovery                                    | 🧭   | `worker.py`                          | Yes                        |
| 38.1      | Token use per real task                                       | 📊   | `usage_records` from 2026-12-08 runs | Yes                        |
| 39.1      | Feature status matrix                                         | 📊   | `01-feature-inventory.md`            | Yes                        |
| 41.1      | Roadmap timeline (phases, not dates)                          | 🧭   | `roadmap.md`                         | Yes                        |

## Figures that must not be produced

These would require inventing an interface or a result:

- A connected Gmail, Outlook, Slack, HubSpot or QuickBooks screen.
- An email actually sent by an agent.
- A WhatsApp, Xero, billing checkout, SSO or semantic-search screen.
- A visual drag-and-drop workflow canvas.
- Any dashboard with figures that aren't in the demo database.
- Customer logos or testimonials.
- Benchmark, load-test or penetration-test charts.

**Counts** (computed from the rows above; 90 rows, where 22.2–22.9 and 30.1–30.4 are groups of
8 and 4 figures):

- 📷 screenshots: 26 rows, all producible now (a few need demo data added first). Fig. 20.2 is
  both a diagram and a screenshot.
- 🧭 diagrams from code: 51 rows.
- 📊 charts: 7.
- 🎨 illustrations: 2.
- 🔷 illustrative sequences: 5 rows.
