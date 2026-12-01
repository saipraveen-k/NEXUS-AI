# @nexus/api

FastAPI modular monolith for NEXUS AI. Python 3.12, managed with uv.

```bash
uv sync                                          # install
uv run uvicorn app.main:app --reload --port 8000 # run (needs .env at repo root)
uv run alembic upgrade head                      # migrate
uv run ruff check . && uv run ruff format --check .
uv run mypy                                      # strict
uv run pytest                                    # unit tests
RUN_INTEGRATION_TESTS=1 uv run pytest -m integration   # needs PostgreSQL + Redis
```

```
app/
  main.py            app factory, lifespan (engine + Redis), middleware, routers
  core/              config, structured logging, request-ID middleware, error envelope
  api/v1/            versioned routers (/api/v1)
  db/                SQLAlchemy base + async engine, Redis client
  schemas/           Pydantic request/response models
  services/          business logic (health checks)
migrations/          Alembic environment and revisions
tests/unit           isolated tests; no real infrastructure
tests/integration    real PostgreSQL/Redis (opt-in)
```

The same commands run through Turbo from the repo root (`pnpm lint`, `pnpm test`, …) via this
directory's `package.json`.
