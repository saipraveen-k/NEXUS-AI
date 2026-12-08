#!/usr/bin/env bash
# Back up the NEXUS AI database to a compressed pg_dump archive.
#
#   scripts/backup.sh [output-dir]        (default: ./backups)
#
# Writes nexus-<db>-<UTC time>.dump and a matching .sha256. The archive keeps ownership,
# grants and row-level-security policies, which tenant isolation depends on. It contains
# customer data and encrypted credentials: store it encrypted, with restricted access, and
# keep CREDENTIALS_ENCRYPTION_KEY separately (a backup without the key can't decrypt tokens).
# Redis holds only caches and rate-limit counters and isn't backed up.
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/lib/pg.sh

out_dir="${1:-backups}"
mkdir -p "$out_dir"
umask 077
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
file="$out_dir/nexus-${PG_DB}-${stamp}.dump"

pg_tool pg_dump -d "$PG_DB" --format=custom --compress=6 >"$file.partial"
mv "$file.partial" "$file"
sha256_of "$file" >"$file.sha256"
printf 'Backup written: %s (%s bytes, sha256 %s)\n' "$file" "$(wc -c <"$file" | tr -d ' ')" \
  "$(cat "$file.sha256")"
