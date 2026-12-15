# DB Backup and Restore Runbook

This runbook covers backup and restore for PostgreSQL (primary) and SQLite (local fallback).

## 1) PostgreSQL Backup

### 1.1 Local docker postgres

Run from repository root:

```bash
mkdir -p docker/artifacts/db-backups
docker compose --env-file docker/.env -f docker/docker-compose.yml exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > docker/artifacts/db-backups/template-$(date +%Y%m%d-%H%M%S).dump
```

### 1.2 External postgres

```bash
PGPASSWORD='<db_password>' pg_dump \
  -h <db_host> \
  -p 5432 \
  -U <db_user> \
  -d <db_name> \
  -Fc \
  > <db_name>-$(date +%Y%m%d-%H%M%S).dump
```

## 2) PostgreSQL Restore

### 2.1 Restore into local docker postgres

```bash
docker compose --env-file docker/.env -f docker/docker-compose.yml exec -T postgres sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner --no-privileges' < docker/artifacts/db-backups/<backup_file>.dump
```

### 2.2 Restore into external postgres

```bash
PGPASSWORD='<db_password>' pg_restore \
  -h <db_host> \
  -p 5432 \
  -U <db_user> \
  -d <db_name> \
  --clean \
  --if-exists \
  --no-owner \
  --no-privileges \
  <backup_file>.dump
```

## 3) SQLite Backup/Restore (Local Only)

Backup:

```bash
cp src/backend/template.db src/backend/template-$(date +%Y%m%d-%H%M%S).db.bak
```

Restore:

```bash
cp src/backend/<backup_file>.db.bak src/backend/template.db
```

## 4) Post-Restore Steps

1. Point app to restored DB target.
2. Run migration to head:

```bash
cd src/backend
uv run alembic upgrade head
```

3. Run smoke tests:

```bash
cd src/backend
uv run pytest tests/test_smoke.py
```

## 5) Operational Notes

1. Keep production backups in encrypted storage.
2. Validate restore path regularly; backup without restore test is incomplete.
3. Keep backup retention policy explicit per environment.

## Migration Rollforward Runbook

This runbook defines how to handle migration failures with a rollforward-first policy.
For shared environments and production, do not downgrade by default.

## 1) Preconditions

1. Confirm current target DB and connection settings.
2. Take a DB backup before migration operations.
3. Confirm current revision/head state.

## 2) Baseline Inspection

Run in `src/backend`:

```bash
uv run alembic current
uv run alembic history --verbose
```

## 3) Failure Classification

1. Revision metadata issue:
- Invalid revision naming, broken `down_revision`, duplicated revision.
2. DDL conflict:
- Table/column/index already exists or missing.
3. Data migration issue:
- Constraint/type/length violations.
4. Operational issue:
- Permissions, lock timeout, connectivity.

## 4) Rollforward Procedure

1. Stop automatic deploy retries.
2. Capture failure details:
- failing revision
- SQL/log snippet
- current revision (`alembic current`)
3. Apply forward fix:
- adjust migration logic or add corrective migration revision
4. Re-run:

```bash
uv run alembic upgrade head
```

5. Validate:
- expected schema state
- startup log migration completion
- core API smoke tests

## 5) Guard Rules

1. Revision id format: `NNNN_snake_case`
2. Revision id max length: `32`
3. Never delete already-applied production revisions.
4. Prefer additive and idempotent data migration logic.

## 6) Example: Revision Length Failure

Symptom:
- `value too long for type character varying(32)` on `alembic_version.version_num`.

Action:
1. Shorten offending revision id to 32 chars or less.
2. Update child revision files that reference it in `down_revision`.
3. Rebuild/redeploy and run `alembic upgrade head`.
