# Commit Title

refactor(billing): move startup and health probes to use cases

# Changed File Scope

Billing module and provider port, startup and health workflows, lifespan, admin status, tests and guides.

# Reason

Retire BillingService and remove direct billing configuration reads from lifespan and admin status.

# Design

Use the existing startup boundary and a health probe use case. Share a read-only connectivity probe. Billing verifies configured resources and the provider adapter isolates SDK and startup diagnostics.

# Verification Plan

Focused startup, admin status and provider tests. Run make verify-plan then make verify against main.

# Impact

Preserve startup order, disabled behavior, sanitized failures, health caching and HTTP contracts. No schema changes.

# Loop Alignment

Review startup abort before migrations, resource cleanup and status checks. No mutation, domain events, tasks or frontend runtime changes.

# Verification

- Focused tests passed (124), followed by two admin probe tests covering disabled mode, caching and sanitized failures. Checked read-only SDK requests, mode and permission failures, transport cleanup, and startup abort before migrations.
- Reviewed lifespan, main handler registration and admin status. No BillingService references in the backend. Connection checks discard the response without materializing customer records. No storage changes, events, worker or frontend runtime changes.
- VERIFY_BASE=bb2943c make verify-plan and make verify passed. Backend 619 passed, 4 warnings. Architecture 20 tests. Harness, pinned frontend compatibility, unchanged OpenAPI and git diff --check passed. The focused run emitted Connection._cancel and Argon2 warnings also observed before this step.
- Local fixtures and simulated SDK transport covered the change. No live Stripe, PostgreSQL, Redis, Celery or browser checks.
