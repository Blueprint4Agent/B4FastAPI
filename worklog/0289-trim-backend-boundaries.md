# Commit Title

refactor(backend): separate shared contracts from infrastructure and module wiring

# Changed File Scope

Backend common, services, core, infrastructure, imports, architecture rules, tests and bilingual guides.

# Reason

Remove stale code and separate generic components from concrete resources and application-specific assembly.

# Design

Audit runtime entry points, event and worker registration, service calls and template ownership. Keep portable contracts in common, move technical providers and module bindings to distinct locations, delete only verified unused paths. Preserve request, persistence, error and event behavior.

# Verification Plan

Inspect import and call sites, run architecture checks, make verify-plan and make verify against main. Smoke-test worker registration.

# Impact

Internal Python import paths may change. Preserve public HTTP, task, environment and database contracts.

# Loop Alignment

Check API dependencies, transaction, error, event and worker loops. No frontend runtime, desktop or UI changes planned.

# Verification

- Reviewed all eight service entry points. Retained seven active service files. Replaced the realtime forwarding service with the events use case, post-commit publisher and injected EventBus. Removed the unused publish method and error response selector. Moved object storage adapters out of core and injected storage identity into the profile adapter. No new cross-domain repository imports.
- Verified user-channel isolation, subscription release and post-commit broker outage handling with fake Redis. The targeted event, authorization, photo, storage and layout suite passed 88 tests and both new bus tests passed.
- Ran make verify-plan and make verify with VERIFY_BASE=1052f86. Both jobs passed, including architecture (338 files, 10 tests), harness, onboarding, environment, lint, formatting, 584 backend tests, OpenAPI and pinned B4React contract checks. Four warnings concern unawaited connection cancellation and Argon2 version access.
- Confirmed the four worker tasks load through the existing CLI entry point. Ran the Docker preflight settings snippet against the local backend environment. git diff --check passed.
- No live deployment, external Redis, SMTP, S3 or browser run. Isolated adapter tests cover the changed paths without external writes. No frontend runtime change.
- Pre-merge review found that recovery images could fail the moved configuration import and the admin router still imported storage infrastructure. Updated the deployment script, dependency typing and router checks. Added deployment tests for both package layouts and a broken current image. Updated both deployment guides.
- After review, 52 focused tests passed. Repeated make verify-plan and make verify against 1052f86. All jobs passed with 587 backend tests and five existing warnings (four unawaited connection cancellations and one Argon2 deprecation). No live deployment or browser exercise.
