# Commit Title

refactor(billing): move scheduled subscription reconciliation to a use case

# Changed File Scope

Billing subscription workflow, module, repository, Celery entry point, tests, checks and guides.

# Reason

Remove the remaining billing model and scheduled service dependency.

# Design

Keep scheduling, warnings and database cleanup in the worker. Delegate batch selection and isolated refreshes through Billing. Keep stale selection SQL in the injected repository.

# Verification Plan

Focused worker and billing tests, make verify-plan and make verify against main.

# Impact

Preserve schedule, enable flag, mode, five-minute cutoff, order, limit and locking. No migration or contract change.

# Loop Alignment

Check missed webhook recovery, per-customer failure isolation, worker cleanup and unchanged snapshot reads. No new domain events, mail or frontend behavior.

# Verification

- Eight focused checks passed. Covered stale selection and ordering, mode and feature gates, the 50-customer limit parameter, failure isolation, missed webhook recovery, worker warnings and database disposal after success and failure.
- Reviewed worker invocation, the shared subscription lock and snapshot reads. Per-customer warnings now run at batch completion. Batch lookup errors propagate. No new events, router changes, schema or migration changes.
- VERIFY_BASE=bb2943c make verify-plan and make verify passed. Backend 617 passed, 5 warnings. Architecture 19 tests. Harness, pinned frontend compatibility, unchanged exported OpenAPI and git diff --check passed.
- Used local fixtures and direct task invocation for the billing worker. No live Stripe, PostgreSQL, Redis, deployed Beat or browser checks for this refactor.
