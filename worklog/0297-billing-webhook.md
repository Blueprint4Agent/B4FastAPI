# Commit Title

refactor(billing): move webhook notifications to a use case

# Changed File Scope

Billing webhook route, module, ownership lookup, use case, tests, architecture checks and bilingual guides.

# Reason

Remove the webhook service and cross-domain user join.

# Design

Stream to Billing for bounded verification. Resolve the active account through its public port, sync the subscription and deliver confirmed changes through inbox and notification ports.

# Verification Plan

Focused tests, make verify-plan then make verify against main.

# Impact

Preserve HTTP contract, delivery keys, retry behavior and existing storage.

# Loop Alignment

Review request signature, snapshot refresh, inbox events and mail wakeups. No frontend or scheduled job changes.

# Verification

- Focused tests passed (181) and six overlapping webhook tests passed with new coverage for the body limit, missing configuration, mode mismatch, unknown and inactive owners, and unauthenticated Swagger errors.
- Reviewed all 18 billing routes, main exception registration, account lookup, locked refresh, duplicate and stale notices, inbox publication and mail delivery wakeups. The scheduled reconciliation service and startup/health probes remain separate.
- VERIFY_BASE=bb2943c make verify-plan and make verify passed. Backend 614 tests, five warnings. Architecture 18 tests. Harness, pinned frontend compatibility, unchanged OpenAPI and git diff --check passed.
- Local database fixtures and simulated provider and transport calls covered this change. No live Stripe, PostgreSQL, Redis, SMTP, Celery or browser runs. No database migration, worker or frontend runtime change.
