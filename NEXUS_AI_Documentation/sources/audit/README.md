# NEXUS AI repository audit

This is the evidence base for the NEXUS AI documentation book. It was produced on **2026-12-08**,
before any chapter writing or PDF production.

- **Scope:** the local checkout of `github.com/saipraveen-k/NEXUS-AI` at commit `9728c4e`, plus
  13 uncommitted files:
  - Gemini overload retry and `gemini-3.6-flash` as the default Gemini model;
  - the Research Agent's read-only business tools;
  - doc and checklist updates.
- **No application source code was modified by this audit.**

## How the inventory was built

The inventories were read from the code and the running system rather than from the docs:

| Inventory             | Method                                                                                                                                             |
| --------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| API routes            | Imported every FastAPI router and walked each route's dependency tree to find its access level (`require_role`, org context, sign-in)              |
| Database              | Queried the live database (PostgreSQL 17.12, migration head `0020`): tables, RLS flags, policies, indexes, foreign keys, enums, grants, extensions |
| Agents, tools, models | Loaded `TEMPLATES`, `TOOLS` and `MODELS` from the code; read handler locations with `inspect`                                                      |
| Tests                 | `RUN_INTEGRATION_TESTS=1 pytest --collect-only`; the full suites ran on 2026-12-08 (API 341, web 152, shared 43, all passed)                       |
| Live behaviour        | Real runs on 2026-12-08 against the local stack with Gemini: two agent tasks, one workflow, an approval, sign-in, email delivery, health checks    |
| Discrepancies         | Compared `README.md`, `CHECKLIST.md`, `docs/**`, code docstrings and the book brief with the above                                                 |

The generated files (02, 03, 04b, 05, 07) come from `gen.py`, a script kept outside the
repository. Run it again after code changes so the book and the code stay in step.

## Files

| File                                                                       | Contents                                                                                                |
| -------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------- |
| [01-feature-inventory.md](01-feature-inventory.md)                         | 98 features with status, source paths, tables, endpoints and tests                                      |
| [02-api-routes.md](02-api-routes.md)                                       | All 164 routes with handler, line, access level and summary                                             |
| [03-database.md](03-database.md)                                           | 40 tables (39 + `alembic_version`) with RLS, policies, indexes, FKs, model and migration; 20 migrations |
| [04-agents-integrations-workflows.md](04-agents-integrations-workflows.md) | Agent catalog with verified status, integrations, workflows, industry packs, plans                      |
| [04b-tool-registry.md](04b-tool-registry.md)                               | 38 tools with level, policy, handler and the templates that use them; model catalog                     |
| [05-ui-pages.md](05-ui-pages.md)                                           | 32 web pages and the proxy route, with their components                                                 |
| [06-security-controls.md](06-security-controls.md)                         | 29 security controls with code and tests; what isn't done                                               |
| [07-tests.md](07-tests.md)                                                 | Every API test by file (341) and web test names                                                         |
| [08-discrepancies.md](08-discrepancies.md)                                 | 15 documentation-vs-code discrepancies and 13 corrections to the book brief                             |
| [09-book-outline.md](09-book-outline.md)                                   | Chapter outline with evidence for each chapter                                                          |
| [10-figure-inventory.md](10-figure-inventory.md)                           | Every planned figure, its source and whether it can be produced honestly now                            |

## Headline findings

1. **Maturity.** Of 98 audited features:

   | Status                     | Count |
   | -------------------------- | ----- |
   | Verified live              | 23    |
   | Covered by automated tests | 50    |
   | Built, needs credentials   | 10    |
   | Partial                    | 5     |
   | Planned                    | 8     |
   | Placeholders               | 2     |

   It runs locally and has not been deployed.

2. **The repository's own numbers hold up.** 164 routes (13 public), 35 RLS tables with 112
   policies, and 6/4/28 tools at levels 2/1/0 all match the code.
3. **Docs lagged the Gemini change** (D-01 to D-03). Fixed on 2026-12-08; see below.
4. **pgvector is installed but unused.** Search is PostgreSQL full-text search; semantic search
   is planned (D-06, B-03).
5. **Every OAuth integration is "built, needs credentials".** None has been connected for real
   (B-07).
6. **Workflow conditions are substring checks.** A live run showed a false match (D-12).
7. **RLS works through a role switch (`SET LOCAL ROLE nexus_app`), not `FORCE ROW LEVEL SECURITY`.**
   The sessions that bypass RLS are wider than their docstring says (D-05, S-14).

## Before chapter writing starts

1. Commit (and push) the 13 uncommitted files, so the book cites a public commit.
2. ~~Fix D-01 to D-15~~: done on 2026-12-08, except D-11, which needs no repository change (see
   `08-discrepancies.md`).
3. Phase C: external research (competitors, pricing, literature) with citations.
4. Add a little demo data for the knowledge and CSV-import screenshots (Figs. 16.1, 16.2, 17.3).
