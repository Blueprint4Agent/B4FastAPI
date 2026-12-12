# Commit Title

refactor(auth): isolate signup login and password change use cases

# Changed File Scope

Backend auth service, bootstrap, use cases, modules, infrastructure, tests, architecture checks and bilingual guides.

# Reason

Separate workflow orchestration from persistence and shared clients for the three selected operations.

# Design

Keep HTTP and service entry points. Inject module protocols into use cases. Bind independent adapters to shared resources in bootstrap. Keep signup writes atomic and enqueue verification after commit. Preserve error mapping, login throttling and password compare-and-swap.

# Verification Plan

Run targeted tests, make verify-plan and make verify against the branch base, check contracts and governance.

# Impact

No schema or public contract change. Other workflows remain on existing paths.

# Loop Alignment

Request flows and signup mail dispatch apply. No new realtime events, worker behavior, frontend UI, state or recovery changes.

# Verification

Branch base 0767d81. make verify-plan selected backend and governance. Initial tests exposed stale patches for verification token generation and the JWT clock. Updated the mail test to use the queued link and patched the clock at the provider. Targeted reruns passed.

make verify passed both lanes including 510 backend tests (18 warnings), three architecture fixtures, Ruff, project initialization, environment, governance harness and OpenAPI/B4React contract checks. git diff --cached --check passed. Reviewed module imports, role and request handling, shared session usage, commit order, and error translation. No UI run or live provider, PostgreSQL, Redis or SMTP deployment tests for this backend refactor. Integration fixtures exercise SQLite, in-memory Redis and captured mail.

The scope reuses existing mapped rows and resource managers. Redis proof consumption and revocation are not undone by later SQL failure. OAuth and password reset still use legacy services.
