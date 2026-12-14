# Commit Title

refactor(inquiry): isolate support workflows and transactional notifications

# Changed File Scope

Inquiry service/model, module and public actions, user queries, inbox integration, routers, bindings, metadata, contracts, tests, architecture and bilingual docs.

# Reason

Move inquiry operations to use cases. Keep each module independent of other domain repositories.

# Design

Coordinate User, Inquiry and Inbox through interfaces. Preserve private access, administrator operations, request deduplication, thread limits and transaction boundaries. Persist notifications atomically with changes and publish only after commit. Resolve requester contacts in a batch.

# Verification Plan

Run targeted integration tests, metadata and contract checks, make verify-plan and make verify against main.

# Impact

No intended database, API or worker contract changes. Builds on local Inbox commit 06699c6.

# Loop Alignment

Review request authorization, error mapping, event recipients and post-commit publishing. No worker or frontend runtime edits planned.

# Verification

- Targeted inquiry, inbox and OpenAPI tests passed (30). Covered rollback after recording an inbox item, duplicate reply after closure, unchanged status, thread limit, manager isolation and admin access.
- Temporary SQLite Alembic upgrade to head matched both mappings for columns, unique constraints, index names and foreign keys including delete actions.
- Reviewed route guards, exception handlers, module imports, SQL ownership and after-commit publishing. Checked Swagger examples for all six operations. Only replies expose closed and full errors.
- VERIFY_BASE=bb2943c make verify-plan and make verify passed (592 backend tests, 5 warnings, 13 architecture tests, harness, pinned client and unchanged OpenAPI checks). git diff --check passed.
- Live PostgreSQL row locking and Redis delivery were not exercised. Tests used SQLite and mocked realtime publication. No background worker or browser run because the changes are confined to the backend request path.
