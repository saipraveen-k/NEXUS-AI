#!/usr/bin/env bash
# Runs every Task 001 check and reports PASS/FAIL per step. Exit code = number of failures.
set -u
cd "$(dirname "$0")/.."
failures=0
step() {
  local name="$1"; shift
  printf '\n==> %s\n' "$name"
  if "$@"; then printf 'PASS  %s\n' "$name"; else printf 'FAIL  %s\n' "$name"; failures=$((failures + 1)); fi
}
step "format"            pnpm -s format:check
step "lint"              pnpm -s turbo run lint
step "typecheck"         pnpm -s turbo run typecheck
step "unit tests"        pnpm -s turbo run test
step "web build"         pnpm -s --filter @nexus/web build
step "infra healthy"     docker compose up -d --wait postgres redis
step "migrations"        pnpm -s db:migrate
step "integration tests" bash -c 'cd apps/api && RUN_INTEGRATION_TESTS=1 uv run pytest -m integration'
printf '\n%d check(s) failed\n' "$failures"
exit "$failures"
