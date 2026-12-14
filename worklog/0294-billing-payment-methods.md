# Commit Title

refactor(billing): move payment methods and customer profiles to use cases

# Changed File Scope

Billing module, customer persistence, payment method workflows, contracts, routing, tests, architecture rules and guides.

# Reason

Remove registration, profile and payment method operations from the legacy service.

# Design

Use the existing payment session port. Inject a database session provider for durable reservations, binding and serialized customer changes. Keep ownership, retry and removal rules in Billing. Share customer creation and current subscription reads with the remaining service.

# Verification Plan

Exercise registration, retries, ownership, default changes and removal, generated contracts and SQLite metadata. Run make verify-plan and make verify against main.

# Impact

No planned database or API changes. Leave subscription, invoice, portal, webhook and reconciliation workflows in place.

# Loop Alignment

Check authenticated routes, errors, provider calls and database commits. No new event, task or frontend behavior.

# Verification

- Focused billing, notification, inbox, health and contract checks passed (166 tests). Native payment and Swagger checks including new regression scenarios passed (31 tests, overlapping). Verified expanded default protection, incomplete subscription pages, authentication, safe response fields, retry keys and SDK serialization.
- Reviewed eight authenticated actions, error handlers, SQL transaction ownership and shared subscription and portal callers. Billing infrastructure now owns both table mappings to avoid importing the legacy model. Legacy subscription and webhook queries remain in models/billing.py.
- Temporary SQLite Alembic upgrade to head matched both tables for columns, primary keys, unique constraints, index names and foreign keys including cascade actions.
- VERIFY_BASE=bb2943c make verify-plan and make verify passed (599 backend tests, five warnings, 15 architecture tests, verification harness, frontend contract and unchanged OpenAPI). git diff --check passed.
- Used simulated provider I/O and local fixtures. No live Stripe, PostgreSQL row locking, Redis, Celery worker or browser verification. No changes to event, worker or frontend behavior.
