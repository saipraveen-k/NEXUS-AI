# Backup and restore

NEXUS AI keeps all business data in PostgreSQL. Redis holds only caches and rate-limit
counters, so it is not backed up: an empty Redis loses nothing that matters (people may
need to sign in again).

The scripts run the Postgres tools inside the `postgres` service of `docker-compose.yml`.
To use tools installed on the host instead (for example against a managed database), set
`NEXUS_PG_LOCAL=1` and the usual libpq variables (`PGHOST`, `PGPORT`, `PGUSER`, `PGPASSWORD`,
`PGDATABASE`, `PGSSLMODE`).

## Back up

```bash
scripts/backup.sh            # writes backups/nexus-<db>-<UTC time>.dump and .dump.sha256
scripts/backup.sh /secure/dir
```

The archive is a `pg_dump` custom-format file. It keeps ownership, grants and row-level
security policies, which tenant isolation depends on.

A backup holds customer data and encrypted integration tokens and webhook secrets:

- Store it encrypted with restricted access (`backups/` is git-ignored).
- Keep `CREDENTIALS_ENCRYPTION_KEY` (and any `CREDENTIALS_ENCRYPTION_KEYS_OLD`) in your secret
  store, separate from the backups. Without the key, a restore still works, but
  integrations need to be reconnected.
- Schedule it with cron or your platform's scheduler, and copy the files off the host.

## Restore

```bash
scripts/restore.sh backups/nexus-nexus-20261204T181433Z.dump            # into nexus_restore_<time>
scripts/restore.sh backups/nexus-nexus-20261204T181433Z.dump nexus_dr   # or a name you choose
```

The restore script:

1. Checks the `.sha256` checksum first.
2. Only restores into a new database. It refuses an existing name.
3. Creates the `nexus_app` tenant role if the server doesn't have it yet.
4. Restores in a single transaction. If anything fails, it drops the incomplete database.

To switch over:

1. Stop the API and worker.
2. Point `DATABASE_URL` at the restored database, or rename the databases.
3. Run `pnpm db:migrate`, in case the code is newer than the backup.
4. Start the API and worker again.

## Restore drill

```bash
scripts/backup-drill.sh
```

The drill takes a backup and restores it into a scratch database. It then compares the
following against the live database, and drops the scratch database when done:

- every table's row count
- the migration revision
- row-level security flags and policies
- the tenant role's grants

It exits non-zero on any mismatch. Run it while the system is quiet, because writes between
the backup and the comparison show up as count differences.

**Last run (2026-12-04, dev database):** all four checks passed across 38 tables. The
restore refused an existing database name, a tampered archive (checksum mismatch) and an
invalid database name.
