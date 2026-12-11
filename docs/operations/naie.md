# Deploy and roll back NAIE

## Settings

| Variable              | Default | Meaning                                                                 |
| --------------------- | ------- | ----------------------------------------------------------------------- |
| `NAIE_ENABLED`        | `true`  | `false`: every agent uses its configured model, as before NAIE          |
| `GEMINI_BILLING_TIER` | `free`  | Set to `paid` only if billing is on for the Gemini key's Google project |

Set both for the API **and** the worker. `GEMINI_BILLING_TIER` matters twice: `free` counts Gemini
as costing nothing, and triggers the privacy rules. Saying `paid` about a free key would let
confidential data through.

## Deploy

1. Back up the database ([backup and restore](backup-and-restore.md)).
2. Apply the migration. It only adds tables and one column, so the old version keeps working:

   ```bash
   pnpm db:migrate
   ```

3. Deploy the API, worker and web app.
4. As an admin, open **Settings → AI intelligence** and check the policy. By default (`protect_sensitive`),
   confidential tasks aren't sent to a free-tier Gemini key, **including those of agents fixed to
   a Gemini model**. With only a free key connected, agents that read business data stop, because
   no permitted model is left: connect Claude, use a paid Gemini key, or choose `standard`.
5. Run one adaptive agent and check **History**.

## Verify with real models

Spends real money: at most $0.05 per test, and what you set for the benchmark.

```bash
cd apps/api
RUN_LIVE_AI_TESTS=1 uv run pytest tests/live
```

## Watch

- **Performance**: success rate, cost and time per model.
- **Budget**: spent and held. Holds that stay come from calls that may have been billed.
- Log event `naie.decision`: model, complexity and decision id, no prompt text.

## Roll back

Use the first step that is enough.

1. **One organization**: set its policy to fixed models.
2. **Everywhere**: set `NAIE_ENABLED=false` and restart the API and worker. Nothing is lost.
3. **Remove it**: deploy the previous version first, then downgrade. This **permanently deletes**
   routing history, policies and budget records; agents, tasks and token usage stay.

   ```bash
   cd apps/api
   uv run alembic downgrade 0020
   ```
