# Commit Title

refactor(modules): isolate persistence and resolve interfaces automatically

# Changed File Scope

Module packages, shared providers, use cases, transport, worker entry points, tests, architecture rules and guides.

# Reason

Remove central bindings and keep concrete repositories out of workflows and other modules.

# Design

Expose typed module interfaces from their owning packages. Keep constructor injection and shared client lifetimes. Keep transport, event publication and policy in their respective owners.

# Verification Plan

Check isolated imports and architecture, run make verify-plan and make verify against main.

# Impact

Preserve API, data, transaction and worker behavior. Builds on uncommitted model migration.

# Loop Alignment

Review login, request and session paths, events and notification jobs. No frontend behavior changes.

# Verification

- VERIFY_BASE=bb2943c make verify-plan and make verify passed. Backend 624 passed, 4 warnings. Architecture 421 files and 23 tests passed. Ruff, project initialization, environment, verification harness and API contract checks passed.
- Fresh Python processes imported runtime, Celery mail, application, credential, user schema, notification, OAuth, sign-in and billing webhook entry points. Static scan found no central bindings, foreign module imports inside domain modules or direct module implementations in use cases.
- Reviewed router and domain exception boundaries, transaction-local sessions, API key events and mail worker entry points. Compared SQLite and PostgreSQL generated schema and indexes against the pre-migration baseline with cmp. No differences.
- No live PostgreSQL, OAuth provider, SMTP or payment calls tested. No frontend behavior changed. Intermediate stage. See 0303 for the final interface resolution and verification.
