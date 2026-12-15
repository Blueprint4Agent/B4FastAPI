# Commit Title

refactor(backend): group event, health and principal use cases by responsibility

# Changed File Scope

Use cases, HTTP and admin callers, architecture rules, tests and both backend guides.

# Reason

Keep use case files under the boundaries owning their operations.

# Design

Move stream_events under events, both independent checks under health and the unchanged Principal output under request_access. Keep package initializers empty.

# Verification Plan

Inspect imports and run architecture checks and branch-wide make verify-plan and make verify.

# Impact

Internal imports change. Preserve API, persistence, error handling and delivery semantics.

# Loop Alignment

Review SSE subscription, login, request authentication, readiness and admin connection checks. No event publication, background jobs or UI behavior changes.

# Verification

- Branch-wide make verify-plan and make verify passed, including 707 backend tests, 32 architecture tests and contract checks. git diff --check passed.
- The four moved Python files matched HEAD byte for byte. OpenAPI and Swagger snapshots stayed unchanged. No manual UI or live billing provider test for this import-only change.
