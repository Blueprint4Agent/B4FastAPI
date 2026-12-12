# Commit Title

refactor(auth): hide account locking behind active user validation

# Changed File Scope

Password change use case, user contract, repository and module, regression tests and bilingual guides.

# Reason

Express the active-account requirement without exposing database locking to application logic.

# Design

UserModule.ensure_active rejects an inactive account. The repository checks eligibility for the duration of the change. Preserve SQLite write reservation and PostgreSQL row locking, distinct from ordinary login reads.

# Verification Plan

Exercise the rejection and read paths and run make verify-plan and make verify against main.

# Impact

No HTTP, schema, token, transaction lifetime or error code changes.

# Loop Alignment

Only the password change request guard changes. No event, worker, frontend state or UI changes.

# Verification

Against main 0767d81, make verify-plan selected backend and governance. make verify passed both lanes, including 513 backend tests, architecture and harness checks, Ruff, environment and project checks, and the OpenAPI/B4React contract check. git diff --cached --check passed.

The isolated guard test initially lacked the APIKey mapper registration. After registering the existing mapping in the test, the three guard cases and the password change integration test passed in the original workspace. Reviewed the user boundary, auth errors, and SQL and session ordering. SQLite integration and PostgreSQL statement compilation were exercised. No live PostgreSQL contention, external provider or browser tests were run for this internal interface change.
