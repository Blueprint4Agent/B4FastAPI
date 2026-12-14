# Commit Title

refactor(inbox): move inbox workflows and persistence into module boundaries

# Changed File Scope

Inbox routes, use cases and contracts, module and SQL adapter, event binding, transactional producers, exception mapping, Alembic metadata, architecture checks, tests and bilingual guides.

# Reason

Replace the remaining inbox service and model file without exposing repository or ORM details to consumers.

# Design

Use the existing InboxModule and template-style use cases. Supply transaction-local sessions, enforce ownership and soft deletion in queries, keep message rules in the domain and emit realtime changes only after commit. Preserve atomic welcome and inquiry writes and idempotent billing delivery.

# Verification Plan

Exercise inbox, inquiry, billing, signup and OAuth flows, schema registration, architecture and API compatibility. Run make verify-plan then make verify against the parent notification commit.

# Impact

No API, database schema, worker or configuration changes intended. This branch builds on local commit cea2b0e.

# Loop Alignment

Review account and admin HTTP paths, cross-user filtering, realtime and webhook replay. No changes to background mail or frontend runtime.

# Verification

- Ran make verify-plan and make verify against the main merge base bb2943c, including the prior notification work. Both jobs passed (591 passed, 5 warnings), including architecture checks, governance harness, environment, lint, formatting, OpenAPI and pinned frontend contracts.
- 70 targeted tests passed across inbox, inquiry, billing, account and schema flows. Confirmed rollback before event publication, owner-only access, per-operation Swagger errors, stable read timestamps, high-water reads and billing replay after soft deletion.
- Upgraded temporary SQLite to Alembic head and checked inbox columns, unique delivery index and owner deletion cascade. The existing user and inquiry producers use the inbox module bound to their transaction until their own migrations. No cross-domain module repository import.
- git diff --check passed. External PostgreSQL, Redis, Stripe and browser sessions were not exercised. Isolated database and provider fixtures cover the changed paths. Background mail and frontend runtime were unchanged.
