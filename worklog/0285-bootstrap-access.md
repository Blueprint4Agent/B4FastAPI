# Commit Title

refactor(auth): move bootstrap access checks into identity and authorization

# Changed File Scope

Request guards, authentication service, AuthorizeAccount, Identity repository, Authorization policy, user model, tests and backend guides.

# Reason

Remove direct settings and user model access for bootstrap checks from FastAPI dependencies.

# Design

Keep bearer checks after authentication and API key checks after owner matching. Authorization determines when to check and rejects restricted accounts. Identity queries its provider through a repository in the use case transaction. Preserve the 403 error mapping.

# Verification Plan

Verify production and development, regular and bootstrap accounts, mixed credential ordering, and no development identity lookup. Run make verify-plan and make verify against main.

# Impact

No schema or public contract change. Keep bootstrap creation, key usage accounting and role checks unchanged.

# Loop Alignment

Only request and domain error paths change. No background tasks, domain events, desktop or frontend work.

# Verification

- make verify-plan and make verify against 6d750cb passed. Backend pytest reported 571 passed, 18 warnings in 68.96s (0:01:08). Architecture, harness, initialization, environment, formatting, lint and API contracts passed.
- Verified regular and bootstrap identities across bearer, key and mixed requests, including 403 precedence and development transaction bypass. Reviewed service assembly, Identity SQL ownership and the existing domain exception mapping registered by main.py.
- git diff --check passed. No deployment or browser run because only backend request handling changed. Runtime modes were exercised through local integration tests.
