# Commit Title

refactor(infrastructure): colocate shared providers with their implementations

# Changed File Scope

Backend infrastructure, module and workflow interfaces, injection discovery, tests, architecture checks and bilingual documentation.

# Reason

Keep shared resource setup with each implementation and remove the central providers package.

# Design

Discover provider modules by convention. Preserve process resources, request storage, and typed automatic resolution. Keep HTTP response and error behavior unchanged.

# Verification Plan

Check discovery, lifespan, events, workers, admin status, architecture and API contracts. Run make verify-plan and make verify against the main merge base.

# Impact

Internal import paths change. No public API, database schema or deployment changes expected.

# Loop Alignment

Check request sessions, post-commit SSE publication, notification transport and worker registration. Frontend code and interactions are unchanged.

# Verification

- VERIFY_BASE=bb2943c make verify-plan and make verify completed successfully across 15 commands. Unchanged frontend checks reused matching receipts. OpenAPI and packaging checks passed.
- Architecture checked 437 files and passed 26 tests. Backend passed 632 tests with three unawaited Connection._cancel warnings and one argon2 deprecation warning. git diff --check passed.
- Discovery found eight resource providers. Verified shared DB access, queue, mail, Redis source and request-specific storage. Admin reads only StatusProbe. Shared SSE data types and the router observation contract remain in common to keep routers independent of infrastructure.
- Exercised API key and inbox delivery and unsubscribe through fakeredis. Celery discovered four tasks and two schedules. No live broker delivery or outbound mail because the checks use test transports. No frontend, desktop or UI behavior changes.
