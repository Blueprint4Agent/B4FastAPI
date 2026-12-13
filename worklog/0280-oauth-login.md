# Commit Title

refactor(auth): separate OAuth login and provider adapters

# Changed File Scope

OAuth module, user and identity persistence, auth service and callback, two use cases, tests and backend guides.

# Reason

Separate provider IO and state from account policy. Remove direct user repository calls from OAuth login.

# Design

Preserve feature gates and callback transport. Use shared Redis for single-use state and isolate provider HTTP. Verify profiles before relational writes. Resolve provider identity first, then active email or new user. Keep linking, inbox and metadata atomic. Publish greeting and session only after commit.

# Verification Plan

Exercise provider payloads, state replay, linking, signup, rollback and gates. Run make verify-plan and make verify against main.

# Impact

No schema or HTTP changes. State consumption survives rollback.

# Loop Alignment

Request, inbox and mail publication apply. No new realtime event, frontend or desktop behavior.

# Verification

- 32 targeted tests passed, including two simultaneous callbacks sharing state, feature gates, Google creation and repeat login, GitHub linking, inactive identity, conflicts, provider failures and DB rollback.
- Against main 6668029, make verify-plan and make verify passed both lanes. Backend 548 passed with 17 warnings. Architecture, Ruff, harness, environment, OpenAPI and pinned frontend compatibility passed.
- Reviewed main exception registration, redirect error mapping, SQL ownership, provider verification, identity uniqueness and post-commit publication. Session generates only the refresh token used by the redirect. Redis GETDEL replaces two operations. Malformed profiles and non-boolean verification flags fail closed. Inactive identities cannot fall through to another email match.
- Existing operator bootstrap retains its separate legacy account creation path. No bootstrap or dependency registrations changed.
- Tests used SQLite, fake Redis, captured mail and mocked HTTP for deterministic failures. No live Google/GitHub, PostgreSQL concurrency, production Redis, SMTP, deployed worker or browser runs. No UI or transport changes. Redis or mail failure after commit cannot undo account creation.
