# Commit Title

refactor(auth): route account operations through use case boundaries

# Changed File Scope

Auth, API key and bootstrap request flows, account and photo adapters, guards, use cases, tests, architecture rules and bilingual guides.

# Reason

Remove the auth service layer and organize routes by user tasks rather than module names.

# Design

Separate password sign-in, OAuth and session management, including session-issued IDs, credential precedence and CSRF checks. Review mail delivery dependencies without changing the mail pipeline. Match v1 route files to use case packages. Keep public task inputs and operations at the package boundary. Use constructor injection, preserve transaction and post-commit boundaries, and keep HTTP parsing in routers. Validate nested outputs with Pydantic at the public use case boundary. Combine declared errors with dependency failures in a separate Swagger view to preserve the pinned client schema.

# Verification Plan

Run focused contract, session, account and integration tests, then make verify-plan and make verify against main. Check OpenAPI, architecture and stale imports.

# Impact

Preserve URL paths, response shapes, cookies, errors, authentication priority and event payloads. No schema or migration changes.

# Loop Alignment

Reviewed main.py handlers, request authentication order, role checks, deletion cleanup, post-commit API key notifications and queued mail. Repositories own relational work. No new worker or public event format. Frontend state, realtime refresh, UI and desktop recovery were outside scope because the pinned client and its contract did not change.

# Verification

On refactor/auth-use-cases with VERIFY_BASE=2d81eef, make verify-plan selected full backend, contracts and governance. make verify passed both jobs (run-uh0hbrxi). Backend pytest passed 581 tests with 5 warnings, including response filtering, authentication, API keys, OAuth, CSRF and Swagger. Architecture checks covered 326 files and 9 tests. Ruff, initialization, environment, verification harness, OpenAPI export and pinned B4React compatibility passed. git diff --check passed.

Checked partial cookie fallback, explicit body precedence, session issuance and post-commit storage. Reviewed the MailJobPublisher adapter, Celery consumer and direct SMTP provider selection. SMTP and Celery delivery implementations were unchanged.

No live provider, production database or browser UI checks. Swagger was checked through TestClient. Service-only operations outside the migrated workflows retain their current routing.
