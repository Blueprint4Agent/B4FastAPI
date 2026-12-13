# Commit Title

refactor(api-key): separate key management and request authentication

# Changed File Scope

API key module, request and management use cases, services, dependencies, error mapping, architecture allowlist, tests and bilingual backend guides.

# Reason

Isolate key generation and hashing, remove ORM and duplicated HMAC handling from request authentication and preserve issued keys.

# Design

Split APIKeyGenerator and APIKeyHasher into independently injected contracts and adapters. Keep NewAPIKey.issue responsible for the issued format. Reuse the keyed digest adapter for authentication and the shared transaction executor for persistence. Keep ownership and valid-use predicates in the SQL adapter. Coordinate current account lookup via module interfaces. Preserve API key errors, bearer-only endpoints and mixed-credential checks.

# Verification Plan

Exercise key compatibility, expiry, revocation, ownership, usage updates, duplicate names, response secrecy and post-commit notification. Run make verify-plan and make verify against main.

# Impact

No key rotation, migration, path or response changes.

# Loop Alignment

Request authentication and realtime key events apply. No worker, browser code or desktop behavior changes.

# Verification

- 34 existing API key, policy and scenario checks passed. Five key integration tests passed after adding three cases for legacy digests and six parallel uses, expiry and invalid keys, ownership, event timing, secret exclusion, and inactive-owner rollback.
- Against main 4b5b606, make verify-plan selected the complete backend and governance lanes. make verify passed both, including 553 backend tests with 17 warnings, architecture, environment, Ruff, harness, OpenAPI and pinned frontend compatibility.
- Reviewed exception mapping and observation codes, dependency order, atomic ownership predicates and post-commit realtime publication. Only the API key SQL adapter can import the key row. The architecture checker permits the specific public result DTOs for these operations and tests reject cross-module persistence access.
- Usage now rolls back when no active owner is found. Later mixed-credential and role checks remain separate. Tests used SQLite and captured publication. Live PostgreSQL concurrency, deployed Redis/SSE delivery and browser checks were omitted because no schema, event transport or UI changed.
- After separating generation and hashing, make verify-plan and make verify passed both lanes against 4b5b606. Backend 555 passed, 17 warnings, including two new tests for issuance and generation-free authentication. Reviewed other modules and kept these stateless adapters local to API keys. External test exclusions remain unchanged.
