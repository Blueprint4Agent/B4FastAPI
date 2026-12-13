# Commit Title

refactor(mail): inject mail transport and task publishing ports

# Changed File Scope

Backend mail and task infrastructure, notification adapters, common wiring, consumers, tests, architecture rules and bilingual documentation.

# Reason

Keep SMTP, broker and worker details out of notification and application code. Preserve all eight account flows and the billing outbox.

# Design

Declare explicit protocol inheritance. Keep failure serialization and storage keys in notification infrastructure, with a synchronous broker hash writer supplied independently of the async cache. Check idempotent writes and archive-only retry on broker errors. Inject a mail transport and task publisher from common providers. Place message formatting and job construction in notification infrastructure. Retain the deployed Celery entry point and task names. Preserve the separation of post-commit publication and durable outbox delivery.

# Verification Plan

Run targeted mail, worker, configuration and architecture checks, then make verify-plan and make verify against main.

# Impact

No intended HTTP, database, task payload, queue or environment changes.

# Loop Alignment

Review request-to-mail triggers, transactional outbox, retry and archive behavior, logging and startup health checks. Frontend, desktop and realtime event formats are outside scope.

# Verification

- Ran make verify-plan and make verify with VERIFY_BASE set to the main merge base c20440a. Both verification jobs passed, including backend checks (582 tests passed with 5 warnings), architecture (335 files and 10 boundary tests), onboarding, harness, environment, OpenAPI and pinned frontend contracts.
- Verified standalone loader registration of all four tasks and identity of the shared app, publisher and transport. Reviewed post-commit delivery, deletion outbox, worker retry, expiration and archival. Whitespace-only mail links are now rejected as malformed.
- No live SMTP delivery or external broker test. Tests use isolated transports, eager task execution and fake Redis. No frontend runtime or realtime changes.
- All 38 mail tests passed, including broker error translation, duplicate failure writes and archive-only retry. The worker uses MailFailureArchive and has no direct Redis import. No live Redis broker used.
- git diff --check passed.
