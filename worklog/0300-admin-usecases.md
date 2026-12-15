# Commit Title

refactor(admin): move status and demo endpoints to use cases

# Changed File Scope

Admin routes, contracts, use cases, module ports and adapters, user and identity projections, lifecycle, tests, docs and architecture checks.

# Reason

Remove remaining services and admin model while preserving public demo privacy and administrator access.

# Design

Use injected monitoring and snapshot ports. Compose separate user and login reads in a transaction. Sanitize before caching. Use request-scoped storage and centralized HTTP error mapping.

# Verification Plan

Focused API, demo, startup and OpenAPI tests then make verify-plan and make verify against main.

# Impact

Preserve three paths, schemas, role gate, mode checks, cache lifetime and no-store. No migration.

# Loop Alignment

Review HTTP, disabled demo and concurrent reads, cleanup and cached health. Read-only without domain events, scheduled work or frontend changes.

# Verification

- Focused admin, demo, startup, storage, health and OpenAPI tests passed (127). Verified disabled access during a load, 30-second expiry, coalescing, retry after failure, host and port removal, alias search, administrator authorization and Swagger error groups.
- Reviewed main request storage binding, global exception handlers, status checks and cache cleanup. User and Identity adapters select only the fields needed for masking in one read transaction. No app.services imports or admin model remain. No HTTP schema, worker, event or migration changes.
- VERIFY_BASE=bb2943c make verify-plan and make verify passed. Backend 623 passed, 5 warnings. Architecture 21 tests. Verification harness, pinned frontend compatibility, unchanged exported OpenAPI and git diff --check passed.
- Local fixtures and simulated external calls covered the refactor. No live external storage, SMTP, Stripe, deployed Redis or browser checks. Frontend runtime unchanged.
