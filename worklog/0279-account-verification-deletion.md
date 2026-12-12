# Commit Title

refactor(auth): separate account verification and deletion use cases

# Changed File Scope

Backend auth routes, service, use cases, module contracts and adapters, tests and bilingual guides.

# Reason

Move code requests, checks and deletion out of AuthService while preserving the account lifecycle.

# Design

Keep HTTP and feature gates stable. Delegate eligibility and email confirmation to modules. Separate checks from consumption. Keep deletion and notification outbox atomic. Run photo and token cleanup and worker wakeup only after commit.

# Verification Plan

Review module boundaries and failure order, exercise auth integration and run make verify-plan and make verify against the branch base.

# Impact

Preserve keys, response codes and database schema. Consumed codes cannot be restored on rollback.

# Loop Alignment

Request, durable notification and mail worker loops apply. No new events, client changes or desktop behavior.

# Verification

- Focused auth and billing checks passed (13) after isolating Redis per test database. Two new route-based cases originally reused the prior account cooldown. The rollback scenario checks proof replay, account survival, outbox rollback and skipped cleanup.
- Against 73fe6dc, make verify-plan and make verify passed both lanes. Backend 538 passed with 16 warnings. Harness, architecture, environment, Ruff, OpenAPI and pinned frontend compatibility checks passed.
- Reviewed router calls, global domain exception mapping, lock and proof order, module imports and worker wakeup. Billing and Notification adapters reuse only their own mapped rows. Photo cleanup uses the existing service through a protocol.
- SQLite and isolated Redis tests cover request behavior. No live PostgreSQL concurrency test, deployed worker, external SMTP, object storage or browser run. Schema, delivery transport and UI contracts are unchanged. PostgreSQL lock behavior was reviewed only.
