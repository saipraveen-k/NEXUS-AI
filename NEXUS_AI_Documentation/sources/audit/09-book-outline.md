# Book outline: NEXUS AI — Complete Research and Technical Documentation

Prepared on 2026-12-08 from this audit. Every chapter lists the audit evidence it must be written
from (F- = feature, S- = security control, D-/B- = discrepancy) and the figures it needs (Fig.
IDs are defined in [10-figure-inventory.md](10-figure-inventory.md)).

**Ground rules for writing**

- A feature is described as working only if its status in `01-feature-inventory.md` is ✅ or 🧪.
  🔑 features are "built, needs credentials". 📋 and ⬜ items are "planned" or "not built".
- Every chapter opens with a plain-language summary, then the technical detail.
- The book documents the AI layer as **Claude and Gemini** (B-01), the deployment as a
  **proposed design** (B-02), and vector search as **planned** (B-03).
- External claims (competitors, pricing, research) need a citation with URL and access date.
  This research hasn't been done yet; it is Phase C.
- Freeze the source first: commit the 13 uncommitted files and record the commit hash on the
  document-status page (B-13).

## Front matter

| Item                                               | Content and source                                                                                      |
| -------------------------------------------------- | ------------------------------------------------------------------------------------------------------- |
| Cover                                              | Title, subtitle "The Autonomous Business Operating System", Fig. 0.1                                    |
| Project information                                | Repository, commit hash, audit date, stack versions (Next.js 16, FastAPI, PostgreSQL 17.12, Redis 8.12) |
| Version and document status                        | Version 1.0 draft; evidence date 2026-12-08; status legend (✅ 🧪 🔑 🟡 📋 ⬜)                          |
| Confidentiality notice                             | "Internal / confidential" unless the owner chooses otherwise                                            |
| How to read this book                              | Audience paths: business reader, developer, researcher, investor                                        |
| Table of contents, list of figures, list of tables | Generated                                                                                               |

## Part I — Introduction and vision

| Ch  | Title                | Must cover                                                                                                                                                                                                                                                          | Evidence                          | Figures       |
| --- | -------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------- | ------------- |
| 1   | Executive summary    | What NEXUS AI is; who it's for; the central idea (agents + approval-bound autonomy + exact business data); **maturity**: 98 audited features, 23 verified live, 50 tested, 10 needing credentials, 5 partial, 8 planned, 2 placeholders; runs locally, not deployed | `01-feature-inventory.md` summary | Fig. 1.1, 1.2 |
| 2   | The business problem | Disconnected tools, manual work, missed follow-ups, scattered knowledge; why single chatbots don't solve it. Framed as problem analysis, not market data, unless cited                                                                                              | External research (Phase C)       | Fig. 2.1      |
| 3   | Vision               | Business operating system concept; AI workforce; human-in-the-loop; multi-industry via packs (F-84). Comparison: traditional vs AI-assisted vs NEXUS AI (conceptual)                                                                                                | F-34–F-41, F-84                   | Fig. 3.1      |

## Part II — System architecture

| Ch  | Title                   | Must cover                                                                                                                                                                                                                                                        | Evidence                                        | Figures             |
| --- | ----------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------- | ------------------- |
| 4   | Overall architecture    | Next.js app and same-origin proxy (F-94); FastAPI modular monolith (19 route modules, 164 routes); worker (F-27); PostgreSQL + RLS (F-11); Redis (rate limits, caches); provider router (F-13); integrations; Docker Compose (F-91). Deployment as planned (F-95) | `02-api-routes.md`, `03-database.md`, F-91–F-97 | Fig. 4.1–4.8        |
| 5   | Repository architecture | Tree with purpose per folder; placeholders called out (F-96, F-97); module dependency map                                                                                                                                                                         | git file list; D-15                             | Fig. 5.1, Table 5.1 |

## Part III — Agentic AI system

| Ch  | Title                                    | Must cover                                                                                                                                                                                                                                                                            | Evidence                                                      | Figures                 |
| --- | ---------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------- | ----------------------- |
| 6   | Agentic AI fundamentals                  | Agent vs chatbot, tool use, planning, context, memory, delegation, approval, recovery; each mapped to NEXUS AI's actual mechanism (memory = conversation follow-ups only, F-25)                                                                                                       | F-20–F-28; cited literature (Phase C)                         | Fig. 6.1                |
| 7   | NEXUS AI agent architecture              | One runtime, ten templates (configurations). Per agent: purpose, instructions, tools and levels, status, limitations (Compliance has no tools; only Research and Sales run live)                                                                                                      | `04-agents-integrations-workflows.md`, `04b-tool-registry.md` | Fig. 7.1–7.5, Table 7.1 |
| 8   | Supervisor and multi-agent orchestration | `delegate_to_agent`, depth-0 rule, child runs, limits; code walk-through of `runtime/engine.py` (`_loop`, `_delegate`)                                                                                                                                                                | F-21, F-28; `test_supervisor_delegates_to_specialist`         | Fig. 8.1, 8.2           |
| 9   | AI provider layer: Claude and Gemini     | **Retitled from the brief.** Router; catalog (7 models); request lifecycle; tool-call translation (Anthropic blocks ↔ OpenAI-compatible); thought signatures; effort; errors (billing, auth, rate limit, overload retry); usage and cost (Gemini priced at 0, D-13); keys server-side | F-13–F-16, F-23, F-24; D-01                                   | Fig. 9.1, 9.2           |

## Part IV — Autonomous work and governance

| Ch  | Title                     | Must cover                                                                                                                                                                                                                                                                        | Evidence             | Figures         |
| --- | ------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------- | --------------- |
| 10  | Agent execution lifecycle | The 12 steps from the brief mapped to real code: `POST /tasks` → `worker.claim` → `executor` (tenant session as creator) → `engine._loop` → `evaluate_tool_call` → tool or approval → `recorder` events → result. Task and run state machines (enums `task_status`, `run_status`) | F-26–F-30, F-34      | Fig. 10.1, 10.2 |
| 11  | Human approval system     | Levels 0/1/2; policy decisions; payload hash; immutability in the database; expiry (1–168 h); idempotency; audit. Worked examples: the **real** pending draft from 2026-12-08; email, Slack and calendar approvals as _illustrative_ (connectors need credentials)                | F-34–F-41, S-16–S-18 | Fig. 11.1–11.4  |
| 12  | Workflow automation       | Five trigger types; ≤ 10 steps; substring conditions and their limit (D-12); run history; failure; the real "Hot lead follow-up" run                                                                                                                                              | F-42–F-47            | Fig. 12.1–12.3  |

## Part V — Business modules

Each chapter: purpose, user experience, pages, backend (service, routes), tables, agent tools,
security, a practical example, real screenshots.

| Ch  | Title                      | Evidence                              | Figures         |
| --- | -------------------------- | ------------------------------------- | --------------- |
| 13  | AI Command Center          | F-48, F-49, F-29, F-31                | Fig. 13.1–13.3  |
| 14  | CRM and Sales Intelligence | F-50–F-54                             | Fig. 14.1–14.3  |
| 15  | Customer Intelligence      | F-50, F-52, F-54                      | Fig. 15.1       |
| 16  | Knowledge Intelligence     | F-55–F-57 (vector search **planned**) | Fig. 16.1, 16.2 |
| 17  | Finance Intelligence       | F-58–F-62, S-27                       | Fig. 17.1–17.3  |
| 18  | Marketing Intelligence     | F-63, F-64 (publishing **planned**)   | Fig. 18.1, 18.2 |
| 19  | Operations Intelligence    | F-65                                  | Fig. 19.1       |
| 20  | Executive Intelligence     | F-66, F-67                            | Fig. 20.1, 20.2 |
| 21  | Enterprise administration  | F-05–F-10, F-40, F-81–F-90            | Fig. 21.1–21.4  |

## Part VI — Data

| Ch  | Title                 | Must cover                                                                                                                                                                                                                                         | Evidence                          | Figures        |
| --- | --------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------- | -------------- |
| 22  | Database architecture | 39 tables + `alembic_version`; 20 migrations; 19 enums; RLS design (`SET LOCAL ROLE nexus_app`, no `FORCE`, system sessions); module ER diagrams; why PostgreSQL (RLS, transactions, exact numerics, full-text search); pgvector installed, unused | `03-database.md`; S-12–S-14; D-06 | Fig. 22.1–22.9 |

## Part VII — Security

| Ch  | Title                 | Must cover                                                                                                                                                               | Evidence                  | Figures        |
| --- | --------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------- | -------------- |
| 23  | Security architecture | Controls S-01–S-29 with code and tests                                                                                                                                   | `06-security-controls.md` | Fig. 23.1–23.4 |
| 24  | Threat analysis       | The brief's 12 threats. For each: impact, current mitigation (S-ids), tests, remaining risk (e.g. prompt injection is lowered, not removed; no pen test), recommendation | S-ids; "Not done" list    | Fig. 24.1      |

## Part VIII — Integrations

| Ch  | Title                    | Must cover                                                                                                                                                                               | Evidence             | Figures        |
| --- | ------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------- | -------------- |
| 25  | Integration architecture | OAuth framework, PKCE, state, encryption, refresh, revoke; each provider with scopes and agent tools; imports and schedules; inbound polling; status labels (🔑 for all OAuth providers) | F-70–F-80; B-06–B-08 | Fig. 25.1–25.3 |

## Part IX — Innovation and research

| Ch  | Title                              | Must cover                                                                                                                                                                                                                                                                                                                                                                                             | Evidence                     | Figures    |
| --- | ---------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ---------------------------- | ---------- |
| 26  | What is innovative                 | The brief's 12 candidates. Each is classified as original implementation decision / useful combination / product differentiation / research contribution / common industry practice, with codebase evidence. Strongest evidence: payload-hash-bound approvals enforced in the database (S-17), deterministic figures with an unverified-number check (F-67), one policy engine across all tools (S-16) | F-, S- ids; Phase C research | Fig. 26.1  |
| 27  | Comparison with existing platforms | Salesforce, HubSpot, Microsoft Copilot, Zapier, Make, n8n, CrewAI, LangGraph. Only cited, current facts. No superiority claims without evidence                                                                                                                                                                                                                                                        | Phase C research             | Table 27.1 |
| 28  | Research opportunities             | Memory, semantic search (pgvector ready), agent evaluation, cost-aware routing (the router already exists), referral matching, structured workflow conditions (D-12)                                                                                                                                                                                                                                   | F-25, F-57, F-13, D-12       | Fig. 28.1  |

## Part X — Applications

| Ch  | Title              | Must cover                                                                                                                        | Evidence   | Figures        |
| --- | ------------------ | --------------------------------------------------------------------------------------------------------------------------------- | ---------- | -------------- |
| 29  | BNI applications   | Implemented: referrals given/received, partner summary, follow-ups, Sales Agent. Proposed: referral matching, meeting summaries   | F-53, F-52 | Fig. 29.1      |
| 30  | Industry use cases | Four have real packs (professional services, e-commerce, SaaS, real estate); the other industries are proposals, clearly labelled | F-84       | Fig. 30.1–30.4 |

## Part XI — Technology and implementation

| Ch  | Title                   | Must cover                                                                                                                               | Evidence            | Figures    |
| --- | ----------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- | ------------------- | ---------- |
| 31  | Technology stack        | Each technology with version and reason (lockfiles, `pyproject.toml`, `package.json`)                                                    | lockfiles           | Table 31.1 |
| 32  | API architecture        | 164 routes by module and access level; conventions (`X-Organization-ID`, errors, 202 for queued work); 12 under-documented routes (D-08) | `02-api-routes.md`  | Fig. 32.1  |
| 33  | Development and testing | Setup; environment variables (names only); 341 + 152 + 43 tests with date; CI workflow; what wasn't run                                  | `07-tests.md`; B-12 | Fig. 33.1  |

## Part XII — Deployment and operations

| Ch  | Title                      | Must cover                                                                                                                    | Evidence               | Figures        |
| --- | -------------------------- | ----------------------------------------------------------------------------------------------------------------------------- | ---------------------- | -------------- |
| 34  | Deployment architecture    | **Proposed** design (Vercel, container API and worker, managed PostgreSQL and Redis), production steps from `CHECKLIST.md` §5 | F-95; B-02             | Fig. 34.1–34.3 |
| 35  | Reliability and operations | Leases (120 s), reaping, retries (new task), idempotency, backups and drill (D-07), health checks, rate limits, scaling       | F-27, F-86, F-87, S-08 | Fig. 35.1      |

## Part XIII — Business

| Ch  | Title                | Must cover                                                                                                                                                                                  | Evidence               | Figures         |
| --- | -------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------- | --------------- |
| 36  | SaaS business model  | Existing plan limits (F-81) as the base; prices as hypotheses                                                                                                                               | F-81–F-83              | Table 36.1      |
| 37  | Product positioning  | Target customers, BNI channel, industry packs (as hypotheses where unproven)                                                                                                                | F-84                   | Fig. 37.1       |
| 38  | Cost and scalability | Token costs from official price pages (cited, dated), measured token counts from real runs (e.g. 18,111 in / 4,716 out for the research task), infrastructure costs with stated assumptions | Phase C; usage records | Table 38.1–38.3 |

## Part XIV — Status and roadmap

| Ch  | Title                 | Must cover                                                                                | Evidence                         | Figures    |
| --- | --------------------- | ----------------------------------------------------------------------------------------- | -------------------------------- | ---------- |
| 39  | Implementation status | Full 98-row matrix                                                                        | `01-feature-inventory.md`        | Fig. 39.1  |
| 40  | Known limitations     | Every 🔑, 🟡, 📋 and ⬜ item, plus discrepancies D-01–D-15                                | inventory, `08-discrepancies.md` | Table 40.1 |
| 41  | Roadmap               | Immediate (fix D-items, deploy, credentials), short, medium, long term, with dependencies | `roadmap.md`, limitations        | Fig. 41.1  |

## End-to-end workflow chapter (between Parts X and XI)

The brief's eight-step scenario is: research → delegation → CRM → draft → approval → send →
record → executive view. These steps are verified:

- research, the CRM answer and the draft-to-approval step: **live** on 2026-12-08;
- delegation: tested.

**Sending through Gmail can't be shown for real** (needs credentials). The chapter shows it as an
illustrative sequence and labels it that way. The other scenarios (finance, marketing,
knowledge, follow-up, scheduled briefing, BNI referral, email-triggered workflow) are described
from code and tests, with each step's status marked.

## Back matter

Conclusion · References (bibliography, Phase C) · Appendices: A repository structure,
B table catalog (`03-database.md`), C API catalog (`02-api-routes.md`), D environment variables
(names only, from `.env.example` and `core/config.py`), E agents, F tools (`04b-tool-registry.md`),
G integrations, H security controls (`06-security-controls.md`), I test evidence (`07-tests.md`),
J glossary.

## Other deliverables from the brief

| Deliverable                                                  | Plan                                                                                               |
| ------------------------------------------------------------ | -------------------------------------------------------------------------------------------------- |
| `NEXUS_AI_Complete_Research_and_Technical_Documentation.pdf` | Chapters above                                                                                     |
| `NEXUS_AI_Architecture_Atlas.pdf`                            | All diagram figures from `10-figure-inventory.md` at full page                                     |
| `NEXUS_AI_Project_Research_and_References.pdf`               | Phase C: method, competitor analysis, references                                                   |
| `NEXUS_AI_Feature_and_Implementation_Matrix.xlsx`            | Built from `01-feature-inventory.md`, `02-api-routes.md`, `03-database.md`, `04b-tool-registry.md` |
| `NEXUS_AI_Documentation_Source/`                             | This folder: audit, chapter sources, diagram sources, screenshots                                  |
