# Commit Title

refactor(notification): move lifecycle outbox into use cases and module adapters

# Changed File Scope

Notification service and model, module, use cases, public bindings, worker, billing caller, CLI, ORM registration, tests, architecture and bilingual guides.

# Reason

Remove the lifecycle mail service and legacy model file while preserving the existing outbox.

# Design

Use cases orchestrate module calls. Module policy owns delivery limits and eligibility. A session-injected SQL repository owns leases, deduplication and persistence. Keep ORM mappings and encryption behind the adapter boundary. Account deletion uses the caller transaction. Billing gets a durable independent insert before wake-up.

# Verification Plan

Run focused lifecycle, billing and notification tests, worker and metadata smoke tests, architecture checks and make verify-plan then make verify against main.

# Impact

No migration, API, queue or operator command changes planned.

# Loop Alignment

Check account deletion, billing webhook, outbox worker, Beat recovery and CLI. No changes planned to UI, realtime contracts or other service migrations.

# Verification

- make verify-plan and make verify against bb2943c passed. Full backend suite (589 passed, 4 warnings), 345-file architecture scan, 11 boundary tests, lint, formatting, harness, environment, onboarding, OpenAPI and pinned frontend contracts passed. git diff --check passed.
- Initial 76 targeted tests passed. Full suite includes new tests for separate billing and deletion gates and recovery from unreadable ciphertext. Checked failed deletion rollback, replay, stale worker leases, retry limits and erasure.
- Upgraded a disposable SQLite database to Alembic head. Verified the unchanged mail_notifications mapping and task registration, listed failure metadata with no payload and retried one synthetic row via the actual operator CLI. No remaining legacy notification imports in backend runtime, tests or migrations.
- No live SMTP, Redis, Stripe or PostgreSQL operations. Isolated adapters and SQLite cover the changed paths. No frontend runtime, realtime or desktop changes.
