# Commit Title

refactor(http): separate shared transport handling from API routers

# Changed File Scope

Backend HTTP helpers, routers, main, architecture checks, tests and bilingual guides.

# Reason

Keep shared HTTP handling outside endpoint definitions and avoid implicit package exports.

# Design

Group HTTP client data, headers, cookies, query parameters, prefix middleware, static files, exception handling, OpenAPI, observation and SSE under app/http. Keep registration in main, request authentication in http/dependencies/authentication.py and endpoint schemas in routers. Use route-specific FastAPI dependencies when collecting client and cookie values. Expose Annotated request aliases, return the existing Principal for authentication, and separate direct response cookie operations and SSE framing from dependency functions. Keep refresh cookie names beside their response writer. The dependency shares only the name calculation. Preserve existing header, session, proxy and error behavior.

# Verification Plan

Compare Swagger before and after, check imports and run make verify-plan and make verify against the main merge base.

# Impact

No intended API, configuration, persistence or authentication changes.

# Loop Alignment

Cover request headers and cookies, OAuth redirects, API errors, SSE framing and frontend base paths. Domain events and worker execution remain unchanged. No frontend state, desktop or UI changes.

# Verification

- make verify-plan and make verify passed with VERIFY_BASE=bb2943c83085a838e5e9c00002c82e0e3c3b1e32. All 15 commands passed or reused matching receipts in run-2zj4856a.
- Backend Ruff, 423-file architecture scan, 29 architecture tests and 637 backend tests passed. Four Connection._cancel warnings and one argon2 deprecation warning remain.
- Swagger matched the pre-move snapshot. OpenAPI export freshness and pinned frontend compatibility passed. git diff --check passed.
- Reviewed request dependencies, exception handling, cookies, OAuth redirects, SSE, static mounting and unchanged persistence boundaries. The request context middleware stays with resource wiring in main. No live external OAuth provider or manual desktop exercise for this transport-only change.
