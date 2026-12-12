# Commit Title

refactor(auth): separate email verification and password recovery use cases

# Changed File Scope

Backend use cases, modules and adapters, auth service, common resources and consumers, legacy persistence, transaction executor, architecture and verification checks, tests and bilingual guides.

# Reason

Keep email activation and password recovery workflows independent of ORM, JWT, Redis and mail queue implementations.

# Design

Use Identity for email identity lookup, User for recipient eligibility and conditional activation, Credential for policy and digest updates, and Verification for single-use links. Notification publishes after commit. Keep password recovery session revocation after a successful database commit and preserve generic responses. Use direct constructor injection.

## Wiring revision

Remove central module and use case registrations and bootstrap resource registration. Keep the business use cases. Use direct constructors at the existing service boundary without factory files or binding callbacks. Keep shared resources separate from the lifecycle. Review the shared session boundary, architecture checks and existing worker cleanup again.

Remove module factories and the binding callback. Pass constructed use cases to the transaction executor. Scope session access to a single execution and verify concurrent use, cleanup and rollback. Keep business code dependent on its own contracts.

## Hash ownership

Remove both auth utilities. Credential owns Argon2 generation and legacy bcrypt verification, offloaded from the event loop. A valid bcrypt fixture failed verification with the original Passlib wrapper and locked bcrypt 5.0.0. Verify that fixture directly with bcrypt. Verification owns challenge timing, purpose, HMAC and Redis atomic operations. Preserve key formats and domain error responses. No factory files or central registrations.

# Verification Plan

Check feature gates, identity eligibility, mail delivery, token reuse and revocation, then run branch verification and review module imports.

# Impact

Keep HTTP shapes and paths, existing keys, mail payloads and database schema.

# Loop Alignment

Request handling, transaction scope and worker publication apply. No event or frontend behavior changes.

# Verification

- Focused auth and feature tests passed (93), then modular auth tests passed (7 including 4 new scenarios). Branch make verify-plan and make verify against 98b1e5b passed both lanes, including full backend (533 passed, 17 warnings), architecture, Ruff, harness, environment, OpenAPI and pinned frontend contract checks.
- Reviewed module imports, transaction and token ordering, router handlers and unchanged mail payloads. Existing OAuth greeting, password-change and deletion code publishers now use Notification to remove queue implementation access from AuthService.
- Tests used SQLite and captured mail publication. New scenarios used in-memory Redis. Live PostgreSQL, deployed workers, external SMTP and browser runs were omitted because schema, queue transport, and UI contracts remain unchanged. A consumed token cannot be restored on database failure. Post-commit Redis failures cannot undo a password reset.
- After removing the central registration files, per-module factories and binding callbacks, 109 focused tests passed. Before moving hashes, make verify-plan and make verify against 98b1e5b passed full backend (534 passed, 17 warnings), architecture, governance, harness and contracts. AuthService directly constructs adapters and injects module interfaces at each call site. The executor scopes session access to the current operation and clears it on success or failure. The external test exclusions above still apply.
- Hash ownership follow-up changed the backend dependency declaration and lock metadata without changing the locked bcrypt version. All 37 focused tests passed, including legacy bcrypt, Argon2, old keyed challenges, purpose isolation, expiry, throttling and concurrent consumption. No app imports of the removed utilities remain. Final make verify-plan and make verify against 98b1e5b passed both lanes with backend 537 passed, 17 warnings, architecture, harness, Ruff and API contracts. The same external environment exclusions apply.
