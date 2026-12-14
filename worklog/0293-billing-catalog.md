# Commit Title

refactor(billing): isolate payment access and move catalog reads to use cases

# Changed File Scope

Billing provider, module, service adapters, catalog endpoints, contracts, tests, architecture checks and guides.

# Reason

Separate configuration and plan reads from legacy services. Keep provider SDK dependencies in infrastructure.

# Design

Inject payment ports into Billing. Expose config and plan use cases and public response contracts. Share price validation across startup and purchases. Preserve existing HTTP errors and provider timeout handling.

# Verification Plan

Check billing, startup, webhooks and OpenAPI. Run make verify-plan and make verify against main.

# Impact

No schema change. Suppress misconfigured public keys that lack the current mode’s public prefix. Keep remaining management endpoints and jobs on their existing workflows.

# Loop Alignment

Review request authorization, error contracts and startup. Check existing event and reconciliation callers for compatibility. No new worker, event or frontend behavior.

# Verification

- Focused billing, inbox, startup, notification, health and OpenAPI tests passed (166 tests, one warning). The first run exposed attribute access on a mapping in notification confirmation. Switched that path to mapping reads and reran successfully.
- Verified the plan use case with a fake payment session, including successful annual pricing, interval mismatch rejection and cleanup on both paths. Reviewed guards, error handlers, payment retries, startup, persistence ownership and webhook callers. No SDK imports remain in application code outside Billing infrastructure.
- VERIFY_BASE=bb2943c make verify-plan and make verify passed. Backend 596 tests, five warnings. Architecture 14 tests. Harness, pinned client compatibility, exported OpenAPI and git diff --check passed.
- No live Stripe calls or external worker, PostgreSQL, Redis or browser runs. Tests use stubbed payment I/O and local fixtures. No change to database schema, task or frontend behavior. Management workflows still use the legacy service and detached provider records until their later migration.
