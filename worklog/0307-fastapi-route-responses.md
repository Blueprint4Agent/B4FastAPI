# Commit Title

refactor(routers): separate FastAPI schemas from use case execution

# Changed File Scope

All HTTP schemas, workflow boundaries, router metadata, exception handling and OpenAPI, dependency annotations, architecture checks, contract tests and guides.

# Reason

Remove the custom route class, error copy decorators and error_contracts module.

# Design

Use APIRouter and responses alongside request and success types. Preserve the pinned client schema and per-operation Swagger examples. Declare endpoint models above route handlers, share only reused HTTP types in routers, pass plain values to workflows and serialize API key events at the publisher. Move executable package functions beside their operations and import each function directly from its feature file. Leave every use case package initializer empty. Keep domain logic unchanged.

# Verification Plan

Compare both schemas and error responses and run architecture tests, make verify-plan and make verify against the main merge base.

# Impact

No changes intended to public URLs, payloads, authorization or data.

# Loop Alignment

Check FastAPI requests, credentials, cookies, OAuth, SSE and response declarations. Check API key event serialization and notification and billing worker entry points after moving their actions. Frontend state, realtime refresh, UI and desktop recovery code are unchanged. The existing provider contract and frontend package checks cover compatibility.

# Verification

- Passed make verify-plan and make verify with VERIFY_BASE=bb2943c83085a838e5e9c00002c82e0e3c3b1e32. All 15 planned commands passed or reused matching receipts in run-0qkgy29w.
- Backend Ruff, 415-file architecture scan, 27 architecture tests and 635 backend tests passed after updating mocks and workflow call sites. Three Connection._cancel warnings and one argon2 deprecation warning remain.
- Compared the Swagger document to the pre-change snapshot with no differences. OpenAPI export freshness and pinned B4React consumer checks passed. Existing 57 HTTP error mappings remain in the exception handler.
- Manually checked router imports, request validation, session-only fields, domain exception handling and unchanged persistence ownership. Removed all 81 re-exports from 21 workflow packages. All 22 use case initializers including the root are empty. Direct imports resolve to feature files for both app and tests. After fixing stale startup mocks, all 33 startup display checks and full verification passed. No live external provider calls or manual desktop exercise for this backend refactor. git diff --check passed.
