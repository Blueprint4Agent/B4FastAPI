# Commit Title

refactor(modules): isolate persistence and resolve interfaces automatically

# Changed File Scope

Account, credential, identity, API key and profile photo persistence, workflows, CLI, fixtures, docs and checks.

# Reason

Remove app/models and legacy cross-domain persistence.

# Design

Move SQLAlchemy tables to module schemas, inject photo storage and SQL ports, compose provisioning, profile and directory across module interfaces. Preserve CLI audit and locks.

# Verification Plan

Compare SQL metadata, run targeted tests, make verify-plan and make verify against main.

# Impact

No intended data, API or CLI changes. Keep location data and attribution together.

# Loop Alignment

Check signup, bootstrap welcome transaction, directory, profile CAS, deletion and role management. No scheduled job or frontend change.

# Verification

- VERIFY_BASE=bb2943c make verify-plan and make verify passed. Backend 624 passed with 4 warnings. Architecture 433 Python files and 22 tests passed. Ruff, environment, project initialization, verification harness, pinned frontend and OpenAPI contract checks passed.
- Targeted auth, API key, inbox, admin and contract checks passed (151 tests). Additional focused checks included welcome rollback, login providers and billing. Reviewed router, error handling, transaction ownership, operator audit, welcome event and photo update boundaries.
- Compared compiled SQLite and PostgreSQL table/index DDL before and after with cmp. Identical. Location JSON and license were byte-identical. No migration required. No live PostgreSQL, SMTP or storage integration run.
- No frontend runtime or background schedule changes. The separate frontend submodule data README still mentions the previous location JSON path. No submodule edit or publication in this step.
