# Commit Title

refactor(auth): validate account state within the user lookup

# Changed File Scope

Signup, login, password change, user and credential modules, SQL adapter and wiring, guard regression tests, bilingual guides.

# Reason

Follow Template policy and entity ownership. Keep validation and persistence strategy inside module boundaries.

# Design

Look up the account and use its ID for the change. The user module handles missing accounts, the entity checks state, and bootstrap selects a protected repository for this operation only. Validate registration and new passwords in the domain. Use a module-bound update and preserve proof consumption and session revocation order.

# Verification Plan

Test active, inactive and missing accounts and check both SQL dialects. Run make verify-plan and make verify against main.

# Impact

No migration, API, error code or Redis changes.

# Loop Alignment

Password change and ordinary user lookup apply. Worker, event and client loops are unchanged.

# Verification

Branch base 0767d81. make verify-plan selected backend and governance. make verify passed both lanes with 516 backend tests (14 warnings), architecture, Ruff, initialization, environment, governance, OpenAPI and B4React contract checks. git diff --cached --check passed. The separate workspace with existing edits passed 25 focused tests and the architecture check.

Reviewed user and credential policy ownership, module imports, authentication errors, API response mapping and ordering of proof, session and SQL changes. SQLite integration and PostgreSQL statement compilation covered storage. No live PostgreSQL, provider or browser tests for this internal backend change.
