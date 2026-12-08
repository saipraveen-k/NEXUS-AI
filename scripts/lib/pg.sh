# Shared helpers for the backup scripts. Sourced, not run.
#
# Postgres tools run inside the docker compose `postgres` service by default. Set
# NEXUS_PG_LOCAL=1 to use pg_dump/pg_restore/psql from PATH instead; they then connect with the
# usual libpq variables (PGHOST, PGPORT, PGUSER, PGPASSWORD, PGDATABASE, PGSSLMODE).

if [ -f .env ]; then
  # Only the variables these scripts need; values are never echoed.
  POSTGRES_USER="${POSTGRES_USER:-$(grep -E '^POSTGRES_USER=' .env | cut -d= -f2- | tr -d '\r')}"
  POSTGRES_DB="${POSTGRES_DB:-$(grep -E '^POSTGRES_DB=' .env | cut -d= -f2- | tr -d '\r')}"
fi
PG_USER="${PGUSER:-${POSTGRES_USER:-nexus}}"
PG_DB="${PGDATABASE:-${POSTGRES_DB:-nexus}}"

# pg_tool <tool> [args...]: run a Postgres client tool with stdin/stdout passed through.
pg_tool() {
  local tool="$1"; shift
  if [ "${NEXUS_PG_LOCAL:-0}" = "1" ]; then
    "$tool" "$@"
  else
    docker compose exec -T postgres "$tool" -U "$PG_USER" "$@"
  fi
}

# psql_value <database> <sql>: one value, no headers.
psql_value() {
  pg_tool psql -X -v ON_ERROR_STOP=1 -d "$1" -tAc "$2" | tr -d '\r'
}

valid_db_name() {
  [[ "$1" =~ ^[a-z_][a-z0-9_]{0,62}$ ]]
}

sha256_of() {
  if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | cut -d' ' -f1
  else shasum -a 256 "$1" | cut -d' ' -f1; fi
}
