# Database

- **Engine:** PostgreSQL 17 with pgvector (`pgvector/pgvector:pg17` locally).
- **Migrations:** Alembic, in [`apps/api/migrations`](../apps/api/migrations), next to the
  SQLAlchemy models they track. Run `pnpm db:migrate`.
- **Conventions:** UUID primary keys (`gen_random_uuid()`), `created_at`/`updated_at` timestamps,
  `organization_id` on every tenant-owned table, RLS policies on tenant tables, and deterministic
  constraint names (`app/db/base.py`).

| Revision | Description                               |
| -------- | ----------------------------------------- |
| `0001`   | Enable `vector` and `pgcrypto` extensions |
