# Commit Title

refactor(infra): centralize database and redis resource wiring

# Changed File Scope

Backend database and Redis resources, bootstrap, existing importers, tests, architecture checks and bilingual guides.

# Reason

Give all modules a single source of connections and keep domain dependencies out of shared infrastructure.

# Design

Move shared SQLAlchemy and Redis implementation into infrastructure. Compose configuration and lifecycle at bootstrap. Preserve session ownership, startup checks, Alembic metadata, worker cleanup and existing adapter contracts.

# Verification Plan

Review startup, request and shutdown paths. Test resource reuse and cleanup. Run make verify-plan then make verify against merged main.

# Impact

Internal wiring only. No schema, HTTP, Redis key or frontend contract change.

# Loop Alignment

Request and startup, realtime broker and worker resource paths apply. No client UI, recovery or event payload changes.

# Verification

- Ran make verify-plan and make verify with VERIFY_BASE=2d48112bbb9d49da334489e1006f256a9f7898ae. Both lanes passed, including 525 backend tests with 18 warnings, Ruff, architecture, environment, project initialization, harness and contract checks.
- Verified distinct DB sessions, SQLite foreign keys, Redis first-use concurrency and cleanup. Reviewed request wiring, migration metadata, startup failures, HTTP error handling, realtime and worker shutdown.
- Skipped live PostgreSQL, external mail, deployed worker and browser runs. This change preserves schema, delivery behavior and UI contracts. Local resource tests cover lifecycle behavior.
