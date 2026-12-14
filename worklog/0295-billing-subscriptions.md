# Commit Title

refactor(billing): move subscription checkout and synchronization to use cases

# Changed File Scope

Subscription APIs and contracts, billing module and SQL repository, webhook and reconciliation callers, tests, checks and guides.

# Reason

Move subscription management out of the legacy service and models.

# Design

Use the payment port and module-owned checkout reservations. Keep policy and version validation in the domain. Project subscription state inside the customer lock and persist only on success. Share sync between HTTP, webhook and scheduled work.

# Verification Plan

Run billing and contract tests, including replay, concurrent reservation, changes and stale state. Run make verify-plan then make verify against main.

# Impact

No intended API, schema or task scheduling changes. Leave invoice, portal and notification orchestration for later steps.

# Loop Alignment

Review authenticated ownership and error responses, duplicate and late events, failure recovery and periodic sync. No frontend changes.

# Verification

- 169 focused billing, health, inbox, mail and contract tests passed. Reran 49 plan and OpenAPI tests including new checks for mismatched customer/mode, unchanged snapshots, rejected writes and operation-specific 409 examples.
- Reviewed authenticated routes, domain error handling, persisted retry keys, checkout replay, version conflict refresh after lock release, schedule recovery, webhook redelivery and periodic sync. Both background callers now use the subscription workflow. They retain their previous selection and notification logic.
- VERIFY_BASE=bb2943c make verify-plan and make verify passed. Backend 602 tests, five warnings. Architecture 16 tests. Harness, pinned client compatibility, OpenAPI export and git diff --check passed.
- Local fixtures and simulated provider I/O only. Did not exercise live Stripe, PostgreSQL row locking, Redis or a running Celery worker. No database schema, frontend or task scheduling changes.
