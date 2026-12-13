# Commit Title

refactor(auth): authenticate bearer users through module contracts

# Changed File Scope

Bearer dependency, authentication service and use case, Session, User, Credential and Identity modules, error mapping, tests and bilingual backend guides.

# Reason

Move JWT decoding and current-user lookup out of the FastAPI dependency. Preserve optional bearer authentication and the complete current-user response.

# Design

The guard extracts the token. Session validates it before relational reads. User checks current account state. Credential and Identity provide password presence and connected providers. Retain the existing mixed authentication and role gates. Reuse the shared transaction executor without new dependency registration.

# Verification Plan

Test invalid and expired tokens, inactive users, response fields, session-only endpoints, mixed credentials and role checks. Run make verify-plan and make verify against the OAuth branch head.

# Impact

No public contract or schema changes. This local branch starts at 8ee90d1 while PR 171 remains open.

# Loop Alignment

Request authentication applies. No event publication, worker job, UI or desktop change.

# Verification

- Existing auth integration suite passed (94). Two new integration tests passed for malformed/expired tokens before lookup, current profile and provider data, and missing/inactive accounts.
- Against 8ee90d1, make verify-plan selected both lanes. make verify passed with backend 550 passed, 17 warnings, Ruff, architecture, harness, environment, OpenAPI and pinned frontend compatibility checks.
- Reviewed exception handlers, optional bearer and mixed credential paths, current role lookup, transaction boundaries and module imports. The dedicated service avoids the dependency cycle through ProfilePhotoService. Shared active_account preserves the password reset error response. No new FastAPI registration.
- Tested locally on SQLite. No live PostgreSQL, deployed Redis or browser testing because no schema, session storage or frontend contract changed. Production bootstrap authorization retains its existing separate query.
