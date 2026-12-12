# Commit Title

refactor(auth): move session and verification tokens behind module contracts

# Changed File Scope

Session and Verification modules, auth use cases, bootstrap, auth consumers, tests and backend guides.

# Reason

Remove shared token helpers and isolate JWT and Redis behind injected interfaces.

# Design

Follow the template's refresh and logout operations with B4FastAPI's stable refresh token and user-wide logout. Session owns validation and renewal. Verification owns single-use links. Bootstrap composes shared clients. Preserve cookie, HTTP and Redis contracts.

## Follow-up design

Remove the auth bootstrap façade. Keep module and use case providers free of operation calls. Inject the shared session factory into the generic transaction executor. Resolve the operation per invocation and map modular errors in the router layer. Check rollback and disabled-feature ordering again.

# Verification Plan

Test token expiry, one-time consumption, CSRF, revocation and API flows. Run branch verification and inspect dependency boundaries.

# Impact

No schema, configuration, frontend contract or queue payload change expected.

# Loop Alignment

Review cookie and explicit refresh, bearer checks, OAuth, signup, reset and account cleanup. Workers deliver existing links. No new events or frontend behavior.

# Verification

- After removing the bootstrap façade, 148 focused tests and 2 transaction tests passed. Final make verify-plan and make verify against 302b2ea selected full backend, governance and contract coverage. Both verification lanes passed, including backend tests (529 passed, 17 warnings), Ruff, architecture, harness, OpenAPI and pinned frontend contract checks.
- Reviewed router handlers and their registration in main, bearer checks, session ownership, CSRF fallback, active user lookup, logout during renewal, account cleanup and link delivery. No sibling repository imports or remaining references to the deleted helpers were found.
- Live PostgreSQL, external delivery, deployed workers and browser runs were skipped because schema, delivery transport and UI contracts are unchanged. Concurrent token tests used fake Redis.
