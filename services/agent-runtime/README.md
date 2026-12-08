# Agent runtime (placeholder)

The agent runtime is implemented inside the API, in
[`apps/api/app/runtime`](../../apps/api/app/runtime), so it shares models, tool policies, row-level
security and tests with the API. It runs in the worker (`pnpm worker`).

This directory stays empty until the runtime needs to be split out. See the
[architecture overview](../../docs/architecture/overview.md#ai-layer).
