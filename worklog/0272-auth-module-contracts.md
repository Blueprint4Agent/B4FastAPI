# Commit Title

refactor(auth): isolate module contracts and login attempt policy

# Changed File Scope

Eight auth module contracts and their consumers, bootstrap, token utility, import guard, regression tests and bilingual backend guides.

# Reason

Keep domain objects and credential digests inside their owning modules and clarify the IP failure counter.

# Design

Use public value contracts, retain the original credential snapshot for conditional writes and separate the retry rule from Redis. Keep existing HTTP translation, database mappings, post-commit mail and session sequencing.

# Verification Plan

Review protocol parity and request and persistence boundaries. Check interface isolation, off-thread password work, retry bounds and token wiring. Run make verify-plan and make verify against merged main.

# Impact

No migration, endpoint, Redis key or error contract changes.

# Loop Alignment

Signup, password login and password change apply. No changes to mail workers, realtime events, client state, desktop recovery or UI.

# Verification

Base 38b941c (merged PR #165). make verify-plan selected backend and governance. The first run encountered a 429 from the shared local Redis challenge counter. Isolated the modular auth tests with the same per-test in-memory Redis approach as the profile tests. All nine focused cases passed. make verify then passed both lanes with 522 backend tests (18 warnings), Ruff, architecture, initialization, environment, harness and OpenAPI/B4React contract checks. git diff --cached --check passed.

Reviewed protocol dependencies, session and credential wiring, original digest comparison, auth error handling and post-commit ordering. Legacy token helpers still serve refresh, OAuth, email and account flows. No live SMTP, PostgreSQL, load or browser checks for this internal change.
