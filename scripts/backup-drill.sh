#!/usr/bin/env bash
# Prove that backups restore: back up, restore into a scratch database, compare every table's
# row count, the migration revision and the row-level-security setup, then drop the scratch
# database. Exit code 0 only if everything matches.
#
#   scripts/backup-drill.sh [output-dir]
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/lib/pg.sh

out_dir="${1:-backups}"
scratch="nexus_drill_$(date -u +%Y%m%d%H%M%S)"
cleanup() { pg_tool psql -X -q -d postgres -c "DROP DATABASE IF EXISTS \"$scratch\"" >/dev/null 2>&1 || true; }
trap cleanup EXIT

backup_output="$(scripts/backup.sh "$out_dir")"
echo "$backup_output"
file="$(sed -n 's/^Backup written: \(.*\.dump\) (.*/\1/p' <<<"$backup_output")"
scripts/restore.sh "$file" "$scratch"

counts_sql="SELECT string_agg(format('%s=%s', c.relname,
  (xpath('/row/n/text()', query_to_xml(format('SELECT count(*) AS n FROM public.%I', c.relname), false, true, '')))[1]::text),
  ' ' ORDER BY c.relname)
  FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
  WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p')"
rls_sql="SELECT string_agg(format('%s:%s:%s', c.relname, c.relrowsecurity, c.relforcerowsecurity), ' ' ORDER BY c.relname)
  || ' policies=' || (SELECT count(*) FROM pg_policies WHERE schemaname = 'public')
  FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
  WHERE n.nspname = 'public' AND c.relkind = 'r'"

failures=0
check() {
  local name="$1" sql="$2" source restored
  source="$(psql_value "$PG_DB" "$sql")"
  restored="$(psql_value "$scratch" "$sql")"
  if [ "$source" = "$restored" ]; then echo "PASS  $name"
  else echo "FAIL  $name"; failures=$((failures + 1)); fi
}
check "row counts in every table" "$counts_sql"
check "migration revision" "SELECT version_num FROM alembic_version"
check "row-level security and policies" "$rls_sql"
check "tenant role grants" \
  "SELECT count(*) FROM information_schema.role_table_grants WHERE grantee = 'nexus_app'"

tables="$(psql_value "$scratch" "SELECT count(*) FROM pg_tables WHERE schemaname = 'public'")"
echo "Compared $tables tables. Scratch database $scratch is dropped on exit."
exit "$failures"
