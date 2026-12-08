# @nexus/api

FastAPI modular monolith for NEXUS AI, including the agent runtime and the background worker.
Python 3.12, managed with uv.

```bash
uv sync                                          # install
uv run uvicorn app.main:app --reload --port 8000 # run (needs .env at repo root)
uv run python -m app.worker                      # background worker
uv run alembic upgrade head                      # migrate
uv run ruff check . && uv run ruff format --check .
uv run mypy                                      # strict
uv run pytest                                    # unit tests
RUN_INTEGRATION_TESTS=1 uv run pytest -m integration   # needs PostgreSQL + Redis
uv run python -m app.cli set-plan <slug> <free|team|business>
uv run python -m app.cli rotate-credentials      # re-encrypt with the current key
```

```
app/
  main.py            app factory, lifespan, middleware, routers
  worker.py          task worker, workflow and sync ticks
  cli.py             operator commands
  core/              config, logging, errors, security, crypto, money, fx, plans, TOTP
  api/               dependencies (auth, organization, roles) and /api/v1 routes
  db/                SQLAlchemy base, tenant and system sessions, Redis
  models/            SQLAlchemy models
  schemas/           Pydantic request and response models
  services/          business logic for each module
  runtime/           agent engine, executor, recorder, workflows, inbound triggers
  tools/             tool specs, registry and policy engine
  ai/                model catalog and the Claude provider
  agents/            agent templates, industry packs, agent service
  integrations/      OAuth framework, provider catalog, signed webhooks
migrations/          Alembic environment and revisions 0001-0020
tests/unit           isolated tests; no real infrastructure
tests/integration    real PostgreSQL and Redis (opt-in)
```

The same commands run through Turbo from the repo root (`pnpm lint`, `pnpm test`, ...) via this
directory's `package.json`. Architecture: [docs/architecture/overview.md](../../docs/architecture/overview.md).
