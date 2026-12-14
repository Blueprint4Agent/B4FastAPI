# Commit Title

refactor(billing): move invoice and portal endpoints to use cases

# Changed File Scope

Billing invoice and portal actions, routes, response contracts, domain policies, startup verification, tests and guides.

# Reason

Finish moving ordinary billing endpoints away from BillingService and mixed legacy models.

# Design

Route invoice and portal operations through public actions. Use Billing repository and payment ports. Share portal restrictions with startup and keep owner and mode checks in Billing.

# Verification Plan

Run focused billing and OpenAPI tests, architecture checks, make verify-plan and make verify against main.

# Impact

Preserve paths, authentication, caching, idempotency, return URL and HTTP contracts. No storage changes.

# Loop Alignment

Check request, startup and provider error paths. No change to notifications, events, scheduled tasks or frontend runtime.

# Verification

- Corrected router import shadowing and a test path typo. Focused billing and contract tests passed (172), followed by 76 overlapping API, portal and Swagger tests. Added missing mode coverage in the full run.
- Reviewed all 17 non-webhook operations and the remaining webhook service dependency. Billing checks each invoice owner and mode, including cursor and detail. Startup and session creation reject unsafe portal settings, including mismatched configuration IDs. Verified no writes on rejection, retry identity and redirect filtering.
- VERIFY_BASE=bb2943c make verify-plan and make verify passed. Backend 611 tests, five warnings. Architecture 17 tests. Harness, pinned frontend compatibility, unchanged exported OpenAPI and git diff --check passed.
- Used local fixtures and simulated provider I/O. No live Stripe, PostgreSQL, Redis, Celery or browser checks. No migrations or changes to worker or frontend behavior.
