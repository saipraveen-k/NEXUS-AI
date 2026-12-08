#!/usr/bin/env bash
# Restore a backup made by scripts/backup.sh into a NEW database.
#
#   scripts/restore.sh <file.dump> [target-db]   (default target: nexus_restore_<UTC time>)
#
# It never writes into an existing database: the target must not exist. To switch over,
# stop the API and worker, point DATABASE_URL at the restored database (or rename databases)
# and start them again. The checksum written next to the backup is verified first.
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/lib/pg.sh

file="${1:?Usage: scripts/restore.sh <file.dump> [target-db]}"
target="${2:-nexus_restore_$(date -u +%Y%m%d%H%M%S)}"
[ -f "$file" ] || { echo "No such file: $file" >&2; exit 1; }
valid_db_name "$target" || { echo "Invalid database name: $target" >&2; exit 1; }

if [ -f "$file.sha256" ]; then
  [ "$(sha256_of "$file")" = "$(tr -d ' \r\n' <"$file.sha256")" ] || {
    echo "Checksum mismatch for $file: refusing to restore." >&2; exit 1; }
else
  echo "Warning: no $file.sha256 to verify against." >&2
fi

exists="$(psql_value postgres "SELECT 1 FROM pg_database WHERE datname = '$target'")"
[ -z "$exists" ] || { echo "Database $target already exists: choose a new name." >&2; exit 1; }

# The tenant role is cluster-wide, so a fresh server needs it before grants can be restored.
pg_tool psql -X -q -v ON_ERROR_STOP=1 -d postgres -c \
  "DO \$\$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'nexus_app') THEN CREATE ROLE nexus_app NOLOGIN; END IF; END \$\$;"
pg_tool psql -X -q -v ON_ERROR_STOP=1 -d postgres -c "CREATE DATABASE \"$target\""
if ! pg_tool pg_restore -d "$target" --exit-on-error --single-transaction <"$file"; then
  echo "Restore failed; dropping the incomplete database $target." >&2
  pg_tool psql -X -q -d postgres -c "DROP DATABASE IF EXISTS \"$target\"" || true
  exit 1
fi
revision="$(psql_value "$target" 'SELECT version_num FROM alembic_version')"
printf 'Restored %s into database %s (migration revision %s).\n' "$file" "$target" "$revision"
