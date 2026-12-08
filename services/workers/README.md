# Workers (placeholder)

The background worker is implemented in [`apps/api/app/worker.py`](../../apps/api/app/worker.py)
and runs with `pnpm worker` (or the `worker` service in `docker-compose.yml`). It executes tasks,
advances workflow runs, polls email and Slack triggers and runs scheduled imports.

See the [architecture overview](../../docs/architecture/overview.md#background-worker).
