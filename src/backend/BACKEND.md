# Backend Engineering Guide

This guide exists because the project is optimized for agentic coding patterns, and both agents and humans are expected to follow the same conventions to maintain highly consistent, high-quality outcomes.

## 0) Scope and Priority

- Scope: everything under `src/backend`.
- Read order before backend work:

1. Root `AGENTS.md`
2. This document (`src/backend/BACKEND.md`)
3. Test guide (`src/backend/TEST.md`) when adding/changing tests

- Priority on conflicts:

1. Root `AGENTS.md`
2. This document
3. Local file comments and existing code style

## 0.1) Backend Project Structure

```text
src/backend/
  alembic/
    env.py
    versions/
      0001_*.py
      0002_*.py
      ...
  app/
    injection.py
    cli/
      export_openapi.py
      manage_notifications.py
      manage_user_role.py
    config/
      application.py
      runtime.py
      base_path.py
    common/
      domain/
        email.py
      exceptions.py
      transaction.py
      usecase.py
      events.py
      logging.py
      observability.py
    modules/
      <domain>/
        __init__.py
        exceptions.py
        interface.py
        module.py
        repository.py
        domain/
        infrastructure/
          schema.py
          repository.py
    usecases/
      admin/
      inbox/
      inquiry/
      billing_webhook/
      billing_invoices/
      billing_portal/
      billing_subscription/
      billing_account/
      billing_catalog/
      notifications/
      events/
        stream_events.py
      registration/
      sign_in/
      oauth/
      session/
      account_recovery/
      my_account/
      user_directory/
      developer_access/
      request_access/
        principal.py
      startup/
      health/
        get_readiness.py
        check_billing_connection.py
    infrastructure/
      application/
        interface.py
        provider.py
      object_storage/
        provider.py
      observability/
        provider.py
        logging.py
        health.py
        tracing.py
      realtime/
        provider.py
        publisher.py
        stream.py
      database/
        provider.py
        base.py
        config.py
        session.py
        migrations.py
      redis/
        provider.py
        config.py
        client.py
        interface.py
        hash_writer.py
      mail/
        provider.py
        config.py
        interface.py
        smtp.py
      celery/
        provider.py
        context.py
        config.py
        interface.py
        client.py
      transaction.py
    workers/
      app.py
      tasks.py
      mail.py
      notifications.py
      billing.py
    http/
      dependencies/
        authentication.py
        cache.py
        client.py
        cookies.py
        forms.py
        language.py
        query.py
      responses/
        cookies.py
        sse.py
      middleware.py
      frontend.py
      exception_handlers.py
      openapi.py
      observation.py
    routers/
      common/
        requests.py
        responses.py
        types.py
      v1/
        registration.py
        sign_in.py
        oauth.py
        session.py
        account_recovery.py
        my_account.py
        user_directory.py
        developer_access.py
        events.py
    main.py
  alembic.ini
  pyproject.toml
```

## 0.1.1) Directory Responsibilities

- `app/common/` holds shared contracts. Each shared resource lives beside its implementation in `app/infrastructure/<resource>/provider.py`.
  Shared and module-specific `infrastructure/` directories own external library calls.
- Leave module `__init__.py` files empty. Declare only contracts in `module.py` constructors.
  For example, credentials require `CredentialRepository` and `PasswordHasher`. Each implementation
  inherits its `Protocol` directly. No registration list is needed.
- On first use, `app/injection.py` discovers implementations in module files, module infrastructure
  and `app/infrastructure/*/provider.py`. Zero-argument `provide_*` functions supply settings snapshots and resources
  by return type. At public entry points, `@inject` resolves keyword-only protocols and use cases.
  Missing, duplicate and circular dependencies are errors. Modules and workflows must never call the
  container or construct adapters.
- `app/config/application.py` owns application mode and public paths.
  `runtime.py` loads .env once per process and binds typed configuration objects.
  Database, Redis, mail, Celery, storage, telemetry and realtime settings live in
  `app/infrastructure/<area>/config.py`. Session, login attempts, OAuth, verification
  and billing own their respective module infrastructure configuration.
- Shared providers inject narrow configuration into adapters and values into policies
  and entities. Services, routers, models, use cases and domain code do not read
  environment variables or configuration objects directly. Application and worker
  entry points wire resources. EMAIL and ROLE remain CLI inputs for role management.
  `app/main.py` registers prefix middleware from `app/http/middleware.py` and mounts the frontend from `app/http/frontend.py`.
  Use annotated parameters such as `CurrentUser`, `SessionUser` and `CurrentClient` from `app/http/dependencies/`. Authentication returns a Principal. FastAPI applies the endpoint response model. Keep explicit response operations under `app/http/responses/`.
  Authentication stays in `app/http/dependencies/authentication.py`. HTTP helpers must not import routers, modules or infrastructure. Pass the event schema to OpenAPI registration from main.

- Infrastructure and entry points
1. `app/main.py` owns the application lifespan.
2. Readiness and admin status check database and Redis through `DependencyProbe`.
3. `app/infrastructure/observability/` implements logging, metrics, tracing and probes.
4. `app/infrastructure/mail/provider.py` and `app/infrastructure/celery/provider.py` bind shared transports to infrastructure settings.
   Notification adapters declare `MailTransport` and `TaskPublisher` contracts.
   The module receives only the enabled flag, base URL, brand and lifetimes. SMTP and broker settings stay private.
5. `app/http/openapi.py` defines HTTP error responses and OpenAPI models.
6. Transport lives in `app/infrastructure/realtime/`. The router encodes frames in `app/http/responses/sse.py`.
7. `app/workers/` runs workers. `app/modules/notification/infrastructure/` builds jobs and renders mail.
8. Do not scatter direct `os.getenv(...)` usage across routers/use cases/modules

- Shared resources and lifespan
1. `app/infrastructure/database/` owns the ORM base, engine, session factory and migration runner.
2. `app/infrastructure/redis/` opens one verified client lazily and releases failed connections.
3. `app/infrastructure/database/provider.py` and `app/infrastructure/redis/provider.py` bind shared resources. Reuse them in adapters,
   workers and commands. Sessions are separate per operation. Shared infrastructure cannot
   import modules, services, models or app.main.
4. `app/main.py` orchestrates startup and cleanup. Close Redis even when database
   disposal fails. Keep the bootstrap account on the individual FastAPI application's state.

- `app/modules/<domain>/infrastructure/schema.py`
1. Module infrastructure owns SQLAlchemy tables and queries. Alembic registers each schema explicitly. User owns the users and role audit tables. Identity, Credential and API Key each own their tables and use foreign keys with cascading deletes.
2. Profile photo persistence maps only the required user columns locally. Keep revision checks and ambiguous write recovery. Do not import another module's repository.
3. Use cases combine profile fields with password presence and provider names. Development bootstrap writes the account, login identity and welcome message in one transaction. Operator role changes retain the last-admin lock and audit.
4. Declare Pydantic models above the endpoints that use them. Group shared HTTP models in `app/routers/common/` by requests, responses (including `PageResponse`) and shared field types. The user domain owns the profile location catalog, license and validation policy. The architecture check rejects imports from the retired services and models packages.

Keep values used by one module in its domain, including `credential/domain/password.py` and `user/domain/nickname.py`. Reserve `common/domain` for values whose rules are shared by multiple modules. User, Identity and Billing validate addresses with the `Email` value in `common/domain` before registration, lookup or payment provider calls. Credential uses the same `Password` policy on signup, login, change and reset. A policy violation returns 422 before digest verification. User applies its Nickname value during signup and profile edits and validates profile locations. Pydantic validates field lengths, collection bounds and code formats before calling the use case. EmailInput builds a shared Email once. Account and billing inputs carry it to the owning module and email repositories unwrap it for SQL. Billing alone trims email whitespace. The HTTP handler returns 422 errors with type, location and message, omitting submitted values and exception context.

Domain values enforce input rules for direct module calls and HTTP requests. User validates RegionCode and KeyboardShortcuts, including conflicts after resolving platform modifiers. VerificationCode preserves leading zeros and accepts six ASCII digits. InquirySubject and InquiryBody trim input before checking length. Billing validates Address before opening a payment session. HTTP models describe these constraints for OpenAPI and handle request structure.

- `app/routers/`
1. HTTP transport layer only (request parsing, response mapping, status/response declarations)
2. Calls public use cases and lets domain exceptions propagate to the global app handler
3. Must not contain domain business orchestration logic

- `app/usecases/` and `app/modules/`
1. Use case constructors declare module interfaces. Modules enforce policy and use their own repository or adapter ports.
2. The admin router exposes status and two demo reads. The admin module receives a status probe, a demo cache and a keyed alias generator. The probe reads request-scoped storage and shared health checks.
3. User and Identity read separate projections in one transaction. The demo policy masks identifiers, rounds dates to UTC days and removes connection addresses before caching. Only aliases are searchable.
4. Concurrent reads share a 30-second snapshot per process. Check demo access before and after loading. Clear snapshots at startup and shutdown.

- `app/http/responses/cookies.py` owns refresh cookie names, settings and cleanup. The reader in `dependencies/cookies.py` shares only `refresh_cookie_names`.
- `app/cli/` contains role management, notification recovery and OpenAPI export commands.

- `app/usecases/startup/` and `app/usecases/health/check_billing_connection.py`
1. Startup validates the billing configuration, verifies read access and checks the configured portal and prices before migrations. The provider adapter handles disabled mode, transport cleanup and sanitized startup failures.
2. Admin status uses the catalog configuration and a cached connection check. Both probes read at most one Checkout session. The status check skips portal and price checks.

- `app/usecases/billing_webhook/`
1. Billing limits streamed input to 256 KiB, verifies the signature and mode, and resolves the owner ID. The account module looks up the active profile before any subscription refresh.
2. Refresh from the provider even when mail is disabled. Only confirmed changes create inbox entries and optional outbox mail. Preserve delivery keys across retries and publish inbox changes only for new entries.

- `app/usecases/billing_invoices/` and `app/usecases/billing_portal/`
1. Billing checks the customer and mode on the invoice cursor, every returned invoice and invoice details. An unmapped customer has an empty list.
2. Startup and session creation share portal configuration validation. The server controls the customer, return URL and retry key. Subscription changes and cancellations stay in the subscription workflow.

- `app/usecases/billing_subscription/` and `app/modules/billing/`
1. The subscription router uses four actions for reading the current plan, starting checkout, checking its status and changing plans. Checkout retries share a durable reservation per customer and mode.
2. Read the stored snapshot first. On a miss, lock the customer and check again. Webhook and scheduled reconciliation callers use `sync_subscription` to refresh from the provider under the same lock.
3. The subscription entity checks the requested version and effective date. After a change conflict, release the lock before refreshing the snapshot. Failed refreshes preserve the previous state.
4. Celery calls the `reconcile_subscriptions` use case. Billing selects the batch policy and isolates each refresh. Its repository queries only customers in the configured mode.

- `app/usecases/billing_account/` and `app/modules/billing/`
1. Hosted setup, native card registration, payment methods and customer profiles use eight actions. The authenticated user determines the customer. The module checks ownership, mode, registration status and the subscription default before removal.
2. The SQL adapter commits the retry identity before provider calls, then binds the customer once. Changes use the same customer row lock as subscription management. Both billing tables are mapped in module infrastructure.

- `app/usecases/billing_catalog/` and `app/modules/billing/`
1. The catalog router calls public config and plan actions. Both require authentication and disable caching. Disabled or invalid configuration produces an empty catalog without opening a payment session.
2. Billing validates prices against the configured currency, mode and recurring terms. Startup, checkout and plan changes share this policy.
3. Inject `PaymentProvider` and use `PaymentSession` operations. Only Billing infrastructure imports the Stripe SDK, owns client cleanup and translates SDK errors.

- `app/usecases/inquiry/` and `app/modules/inquiry/`
1. User resolves requester contacts in a batch and supplies active administrator IDs. Inquiry owns thread access, duplicate requests, reply limits and notification recipients.
2. Inquiry changes and Inbox items share one transaction. Only committed changes trigger realtime updates.

- `app/usecases/inbox/` and `app/modules/inbox/`
1. Inbox routes declare their own request and response types and call public inbox actions.
2. The module maps the existing table in `infrastructure/schema.py`. Queries and updates enforce ownership and visibility. Soft deletion retains the delivery key.
3. Account and inquiry producers record items in their current transaction. Billing delivery deduplicates before publishing. Read, delete and delivery events follow a successful commit.

- `app/infrastructure/realtime/`
1. Realtime transport primitives for SSE delivery
2. System event schema (`connected`, `ping`) + broker fan-out (`publisher.py`) + stream heartbeat loop (`stream.py`)
3. Define event names in each module’s `domain/events.py`.
4. The events router passes the authenticated account ID to `usecases/events/stream_events.py`. Publishing and SSE use `EventBus` supplied by `infrastructure/realtime/provider.py`.

- `app/http/dependencies/authentication.py`
1. Dependency injection entry points for auth/session/API-key context resolution
2. Provides request-scoped dependency objects to routers
3. Keeps dependency wiring focused and avoids embedding feature business workflows
4. Centralizes RBAC guards (for example admin-only dependencies) so role checks are not duplicated in routers

- `app/static/`
1. Static frontend artifact location for monolithic deployment mode
2. `app/main.py` can mount `app/static/dist` and serve SPA assets directly
3. Non-API HTML requests can be routed to `index.html` via SPA fallback behavior

## 0.2) Database Application Structure (Including Alembic)

- Runtime application path:

1. `app/infrastructure/database/session.py` initializes DB engine/session factory
2. `app/modules/<domain>/infrastructure/schema.py` defines SQLAlchemy models and schema metadata
3. Modules access persistence through their own repository interfaces.

- Migration/versioning path:

1. `alembic/env.py` loads metadata and migration context
2. `alembic/versions/*.py` stores versioned migration scripts
3. `alembic.ini` configures Alembic runtime behavior

- Role split:

1. Alembic: schema history and controlled migration workflow
2. App runtime DB layer: request-time read/write operations

```mermaid
flowchart TD
    A[Module schema] --> B[Alembic Revision alembic/versions/*.py]
    B --> C[Alembic Upgrade]
    C --> D[Database Schema]
    E[App Runtime app/infrastructure/database/session.py] --> D
    F[Modules] --> G[Repositories]
    G --> E
```

## 0.2.1) Monolithic Static Serving Structure

- This project supports a monolithic serving mode where backend and built frontend are served together.
- Expected static artifact path:
1. `src/backend/app/static/dist/`
- Runtime behavior in monolithic mode:
1. Backend mounts `app/static/dist` as static root
2. Asset files are served directly from the mounted directory
3. For SPA routes (non-API paths with HTML accept header), backend can return `index.html` fallback
- Operational note:
1. If frontend build output is not present under `app/static/dist`, static mount/fallback is skipped

### Account request boundaries

Each migrated `routers/v1/<workflow>.py` imports public functions directly from the matching use case file and passes plain arguments. Registration, password sign-in, OAuth, session management,
recovery, personal accounts, directory access and developer keys are separate workflows.
Keep every use case `__init__.py` empty. Import actions directly, for example `from app.usecases.sign_in.login import login`. Each action constructs its input and executes its operation in the feature file.
The runtime resolves each operation by type. Session issues the session ID and
requires CSRF proof if either refresh credential comes from a cookie.
Guards call `request_access` and development provisioning uses `startup`.
Workflow routers
cannot access models, services, modules, repositories or application state.
FastAPI filters results through the local `response_model`. Declare errors with
`responses=error_responses(action)`. Select `auth="user"` for bearer or API key access and
`auth="session"` for bearer access alone. Swagger shows the action and dependency failures
as per-status examples in `/docs/openapi.json`. The client schema stays at `/openapi.json`.

## 0.3) Request flow

```mermaid
flowchart LR
    R[Router] --> U[Use case] --> M[Module]
    M --> P[Repository] --> D[(DB)]
    M --> A[Adapter] --> X[Provider]
```

## Relational persistence boundary (required)

- Use cases, module logic, routers and authentication dependencies must not acquire/accept DB sessions or execute relational
  CRUD/transaction methods (`add`, `get`, `execute`, `scalar`, `scalars`, `delete`,
  `flush`, `refresh`, `commit`, `rollback`, `begin`). Importing session factories,
  SQL/query builders, SQLAlchemy exceptions, or database drivers into these layers is
  prohibited for those operations, including through helpers or aliases.
- Put SQL predicates, joins, ordering, paging, locks and ORM persistence assignments
  in module repositories. Modules consume
  results; do not move query code into a service-private helper to evade the rule.
- Keep transactions inside the repository. A repository-owned locking context may
  span a provider call when required for consistency, but must never expose its DB
  session; snapshot assignments also belong to repository methods. Preserve atomic
  deletion/outbox writes, compare-and-swap and ambiguous-commit compensation.
- Repository error translation must preserve existing domain codes and causal
  chains. A service may use a storage-independent repository error when it must
  decide compensation; a failed commit is not proof of rollback.
- Use cases orchestrate module operations. Modules own business policy. Repositories may enforce
  transactional invariants, ownership predicates and atomic multi-table operations;
  they must not call services, send mail, publish realtime events or call providers.
- Redis operations are outside this relational boundary. Infrastructure health
  probes live in infrastructure/observability; admin engine metadata inspection is not relational CRUD.
- Review these rules manually before implementation and completion. Existing
  `backend-architecture-check` only checks its documented import boundaries; passing
  it does not establish this policy. No new automated checks/tests enforce it.

### Modular auth workflows

For API keys, OAuth login, signup, email verification and resend, password login (both transports),
password change and recovery, account code requests and checks, account deletion, session refresh, logout and account token cleanup, use this
specialization of the repository boundary. Other paths still follow the existing rules.

- Module interfaces expose standard-library contracts only. User returns UserInfo.
  Credential binds a conditional update to the original digest inside the operation;
  its adapter offloads hashing and verification. Only invoke the bound change after
  proof consumption and renewal revocation, within the same transaction.
- Credential's StoredPasswordHasher generates Argon2 hashes and verifies existing
  Argon2 and bcrypt records off the event loop. Only the adapter imports the libraries.
- Verification owns password-change and deletion codes. EmailCodePolicy sets the
  lifetime, cooldown and budgets. The Redis adapter uses the injected secret to bind
  the HMAC to purpose, user, nonce and code. Checking preserves expiry. Final use
  consumes the challenge atomically.
- Password-change requests require an existing credential. Code requests publish only
  after the recipient lookup commits. Code checks use Verification without a SQL transaction.
- DeleteAccount confirms the email before consuming the code. User rechecks it under
  the role-change lock and protects the last active administrator. Billing checks its
  own checkout history. Notification stages the encrypted notice in the same transaction
  as deletion. Only after commit does the my_account workflow clean the final photo through the
  ProfilePhotoModule contract, clear tokens and wake delivery. Rollback cannot restore the code.
- StartOAuthLogin uses the shared Redis client without opening a SQL session.
  CompleteOAuthLogin consumes provider-bound state once with GETDEL before provider I/O.
  The HTTP adapter exchanges the code and reads the profile. OAuth requires a verified
  address and prefers the verified primary GitHub address. Identity resolves the provider
  identifier first. User falls back to an active email match or creates a verified account.
  A new identity, login metadata and optional welcome inbox item commit together.
  Only new accounts receive a welcome email. Session stores the renewal after commit.
  Callback failures preserve the redirect contract. A failed login needs a fresh state.
- For a supplied bearer token, get_current_token_user calls request_access.bearer and
  AuthenticateUser. Session verifies the JWT before the first SQL query.
  User resolves the active account, Credential reads password presence without loading
  a digest and Identity lists connected providers. These reads share one transaction.
  Invalid tokens retain the bearer 401 response. Missing or inactive users return 404.
  The dependency handles absent credentials.
- The request_access workflow asks Authorization whether the runtime requires a
  bootstrap check. Development skips the extra transaction. In production,
  AuthorizeAccount asks Identity for the bootstrap provider and Authorization
  rejects bootstrap accounts with 403 INSUFFICIENT_ROLE. Bearer access is checked
  immediately after authentication and API key access after mixed owner validation.
- When both credentials authenticate, VerifyCredentialOwners passes their user IDs
  to the Authorization module. Different owners return 403 API_KEY_USER_MISMATCH.
  The comparison uses no storage and runs before role checks.
- API key creation, listing, status changes, deletion and authentication each use
  a transactional use case. NewAPIKey.issue validates APIKeyName before generation.
  Trim surrounding whitespace and require 1–100 characters. Preserve case, symbols and internal spaces.
  NewAPIKey.issue also applies the key prefix and visible length.
  SecureAPIKeyGenerator supplies the random suffix through APIKeyGenerator.
  HMACAPIKeyHasher implements APIKeyHasher for issuance and authentication with
  the existing secret and HMAC-SHA256. Only creation returns the raw value.
- AuthenticateAPIKey checks expiry and revocation on the atomic usage update.
  Active owner lookup, password presence and provider reads share that transaction.
  An unavailable owner rolls back usage. Mixed-credential and role checks still
  run afterwards. Changes and deletes filter by both key ID and owner ID.
  Only public UserInfo and APIKeyInfo snapshots cross the use case boundary.
- The Session token provider implements signing, bearer verification and session ID
  generation. JWT code stays in the Session adapter.
- RefreshToken authenticates the session, looks up an active user and renews the
  existing token and remember-me flag. Session checks cookie CSRF and ownership.
  Redis compares the saved session before extending expiry so logout wins a race.
  Logout revokes all sessions for the user. Redis-only operations skip SQL setup.
- Verification owns email and password reset links. Both preserve separate key
  prefixes and lifetimes and atomically consume the current link once.
  ClearAccountTokens coordinates both modules after account deletion.
- ResendVerificationEmail and RequestPasswordReset resolve an email identity first.
  User selects active recipients and excludes verified accounts from resend.
  Both paths keep a generic response for ineligible addresses. After commit,
  Verification issues a link and Notification requests delivery for eligible users.
- VerifyEmail consumes a link and conditionally activates the account. Welcome mail
  is best effort after commit. ResetPassword consumes its link, checks the active
  account, updates the existing credential and revokes renewal sessions after commit.
  A database rollback cannot restore the link. A Redis failure after commit cannot
  roll back the credential. Notification adapters own queue calls and link formatting.
- login_attempt limits password failures per IP, independently of account and session
  state. Redis stores the first-failure window and count. Domain policy computes
  remaining attempts. Successful login clears the counter.
- Runtime resolution connects module contracts to their adapters. TransactionExecutor receives an
  operation and input. SQL repositories use the injected current_session callable
  to share one session during execution. The executor clears it before after_commit.
  Bootstrap manages application lifecycle only. Use cases coordinate module operations.
  Never import siblings or reference concrete adapters in business code.
- Each module owns its protocols and implementations. SQL adapters reuse only their
  own existing mapped row. Redis adapters request the shared client lazily.
  The mail adapter uses the existing queue. Never register a new pool in a module.
- The infrastructure transaction executor owns begin, rollback and commit for these
  adapters. Signup creates user, credential, identity and welcome inbox item atomically.
  The executor runs verification mail work and login session storage only after commit.
  These external actions cannot roll back the database.
- Use cases orchestrate public operations. UserModule.get_by_id checks existence and
  calls the entity's active-state check before returning UserInfo. Login validates the
  password before checking email verification and counts missing/inactive accounts as failures.
  Registration and Password apply their domain policies even outside HTTP.
- Password change and reset bind a protected user lookup. Change prepares a conditional update,
  consumes the code, revokes renewal and applies the update in the same transaction.
  If the database fails later, proof consumption and revocation are not reversed.
- Router exception handlers map module errors to existing auth responses. The architecture check
  restricts imports and prohibits error handling in use cases. Review actual SQL and
  side-effect ordering manually.

## Router/service interface review (required)

Review responsibility violations separately from consistency conventions. A utility
call or framework type alone is not evidence that another service is needed.

### Required responsibility boundaries

- Review all route entry points, including handlers in `app/main.py`. Business
  workflows that combine user lookup, authentication/session issuance or provider
  decisions belong in use cases or existing services. Handlers parse and render HTTP.
- Routers may directly use pure technical/transport utilities: random session ID
  generation, cookie helpers, language/header parsing, URL construction, logging
  and error-response builders. Do not add forwarding services just to wrap these.
  Core imports are reviewed by their responsibility, not prohibited by directory.
- Route guards in `app/http/dependencies/authentication.py` pass the authenticated role and requested permission
  to `AuthorizeUser` through request_access. The Authorization module
  grants `admin_access` to administrators and `directory_read` to administrators
  and managers. It denies unknown permissions without querying storage.
- Feature-specific decisions such
  as allowing an administrator to read/reply to another user's inquiry belong in
  the feature module or a shared authorization dependency. Pass the authenticated
  actor rather than deciding privileged access in the router. Fixed own/admin list
  scopes identify separate route use cases and may remain explicit use case inputs.
- Cross-service reuse goes through public use-case methods or shared technical
  utilities/adapters. Do not call another service's private methods/provider client.
  Keep provider timeout/error mapping and current-state/ownership checks with the
  operation, rather than exposing raw SDK clients as a substitute public interface.
- Account and API key routers parse cookies and headers. Modules raise domain errors.
  The global handler renders errors and OAuth failure redirects.
  Startup/worker infrastructure failures
  are not automatically HTTP domain failures. Relational persistence follows the
  separate mandatory repository boundary above; Redis is outside that boundary.

### Consistency conventions

- Modules raise `DomainError` with stable codes. Keep provider events and statuses separate.
- Use FastAPI status constants in route response declarations and HTTP responses.
- Share named lifetime/cooldown constants when challenge issuance and response
  metadata describe the same policy. Do not introduce new services/result DTOs just
  to remove duplicate literals, or conflate independent policy values.
- In reviews/worklogs, distinguish confirmed responsibility violations, consistency
  cleanup and allowed existing design. Record a concrete reason for structural
  changes; preference alone is not a defect. These are manual harness rules, with
  no new automatic checker or test requirement introduced by this policy.

## 0.4) Realtime Event Project Pattern

- Rule:
1. Transport lives in `app/infrastructure/realtime/`. The router encodes frames in `app/http/responses/sse.py`.
2. Domain-owned realtime event types must live under `app/modules/<domain>/domain/events.py`
3. Use cases publish through interfaces.
4. Routers must not define/own realtime event enums directly

```mermaid
flowchart LR
    A[Events router] --> B[Events use case] --> C[Stream]
    C --> D[EventBus]
    E[API key / Inbox] --> F[Publisher] --> D
    D --> G[Redis]
```

## 0.5) Backend Runtime Loops

Use these loops as the default check when adding or changing backend behavior. A loop can be marked not applicable, but the reason should be clear before committing.

### 0.5.1) Request Lifecycle Loop

New API behavior should follow this path:

1. Request enters `app/routers/v1/*`.
2. Auth/session/request context is resolved through `app/http/dependencies/authentication.py`.
3. The router calls the matching public use case.
4. Modules request relational reads/writes through repositories; repositories own DB sessions and transactions.
5. The module returns a domain result or raises a domain exception.
6. Router/global handlers map the result or error to the HTTP response.

Routers should not shortcut this loop by embedding service orchestration, direct DB policy, or ad hoc error response construction.

### 0.5.2) Domain Event Loop

When a backend change should be reflected outside the immediate HTTP response, use the domain event loop:

1. A service completes a state-changing domain action.
2. The service publishes a typed domain event through the realtime broker path.
3. Realtime transport serializes and streams the event.
4. Frontend realtime hooks consume the event and refresh or update affected state.

Do not publish transport-specific events directly from routers. Keep event names and payloads domain-scoped and typed under `app/modules/<domain>/domain/events.py`.

### 0.5.3) Background Task Loop

Use the background task loop for work that is slow, retryable, or not required to complete before the HTTP response:

1. Request handling or domain service enqueues a task with the minimum required payload.
2. Worker-owned services execute the side effect.
3. Failures are logged and normalized at the worker/service boundary.
4. Completion or failure emits a status update, domain event, or observable log when callers need follow-up visibility.

Avoid hiding long-running external calls inside request handlers when a queued task would provide clearer retry and failure behavior.

## 1) Formatting and Linting (Ruff-First)

- `src/backend/pyproject.toml` is the source of truth for backend tooling/dependency configuration.
- Use `uv` as the default backend package/runtime workflow.
- Keep `pyproject.toml` and lockfile changes consistent in the same change set.
- Ruff is the single source of truth for Python style.
- Use `make backend-format` when automatic lint fixes/formatting are needed; review
  its diff and preserve unrelated edits. A formatting mutation is not a mandatory
  step when code already passes.
- Before commit, root `make verify-plan` / `make verify` select the required lint,
  format-check, architecture, tests and contracts. Follow `notes/verification.md`;
  explicit standalone commands do not replace or narrow the selected plan.

- Line length and formatting behavior must follow `src/backend/pyproject.toml` Ruff settings.
- Even if `black`/`isort` sections exist, use Ruff commands as the primary workflow.

## 2) Type Annotation Rules

- Prefer built-in Python type syntax.

1. `list[str]`, `dict[str, int]`, `set[str]`, `tuple[int, str]`
2. Optional as `X | None`
3. Union as `A | B`

- Do not use `typing.List`, `typing.Dict`, `typing.Optional`, `typing.Union`.
- Use `Any`, `Literal`, `Annotated`, `TypeAlias` only when truly needed.
- Public functions (router handlers, public service methods, public util functions) must declare return types.
- Private service methods should also declare types whenever practical.

## 3) Mandatory Layering Pattern (Router -> Service -> Repository -> DB)

- Business request flows follow this order. Pure technical/transport endpoints and
  allowed adapters follow the Router/service interface review above without wrapper services:

1. Router: HTTP transport layer only
2. Service: business logic and orchestration
3. Repository: relational queries, mutations, transactions and database failure translation
4. Utilities/Redis/external APIs: separate execution dependencies composed by services

- Router rules:

1. Handle request/response schema mapping, cookies/headers, and response declarations only
2. No business logic, no complex domain branching, no direct DB access
3. Call service methods and let domain exceptions propagate to the registered exception handlers

- Service rules:

1. Single owner of domain business rules
2. Compose repository/Redis/external API operations into final business outcomes
3. Break complexity into private methods (`_...`)

- Util rules:

1. Place reusable helpers used by multiple services
2. Keep password hashing, challenge digests and token handling inside their owning modules
3. Service-specific domain decisions stay in service private methods, not util modules

## 4) Exception Modeling Rules (Required)

- Define exceptions in each module’s `exceptions.py` using `DomainError` from `app/common/exceptions.py`.
- Define each code's HTTP status, default message and OpenAPI group in `HTTP_ERRORS` in `http/exception_handlers.py`.
- Use cases declare failures with `@errors`. Swagger combines them with authentication dependency errors.
- The global handler renders the response directly by code. Use a safe `public_message` only for variants sharing a code. Unmapped codes return a sanitized 500 response.

- Router propagation rules:

1. Route decorator `responses=` must include all domain errors that can be propagated by that handler
2. Do not hard-code raw status numbers such as `400/401/500` in route decorators
3. Do not wrap normal service calls in `try/except` just to convert domain exceptions
4. For redirect-driven endpoints (for example OAuth callback), do not document JSON domain error models in `responses=` when runtime behavior returns redirects for failure paths
5. Keep route decorator response contracts aligned with actual transport behavior (JSON vs redirect) before OpenAPI generation
6. Routers may catch domain exceptions only for transport-specific side effects, such as redirect failure contracts or clearing cookies before re-raising

- Service raise rules:

1. Repositories catch SQLAlchemy/driver failures and translate database details into existing domain exceptions or an explicit repository error contract
2. Services may handle repository errors for workflow/compensation and translate other provider failures into domain exceptions; never catch SQLAlchemy errors or inspect constraint names/error.orig here
3. `app/http/exception_handlers.py` converts `DomainError` instances to HTTP JSON responses through the global exception handler

## 5) Exception Handling and Logging Pattern

- Responsibility split:

1. Repositories normalize database failure causes; services own business recovery and other provider failure mapping
2. `app/http/exception_handlers.py` performs shared domain-exception HTTP conversion and error logging
3. Routers handle only endpoint-specific transport behavior

- Current project logging behavior:

1. The global `DomainError` handler uses `exception_log_level` and `logger.log(... code=...)`
2. Unexpected errors use `logger.exception(...)` to keep stack traces
3. Sensitive data (for example email) must use masking helpers
4. HTTP request correlation uses `X-Request-ID` and `X-Trace-ID`; logs include both values through request context logging
5. Runtime log formatting uses a key-value prefix: `level`, `logger`, `request_id`, `trace_id`, then `message`

- Recommended operational conventions:

1. Always include error code in failure logs
2. Avoid duplicate error logs for the same failure path
3. Preserve original cause on re-raise (`raise ... from error`)
4. Preserve inbound `X-Request-ID` when present and prefer the active OpenTelemetry trace ID; without an active span, use the existing header fallback
5. Keep application log messages in the existing event style: `Event description (key=%s, other_key=%s).`

## 6) Mandatory Pre-Commit Checks

Follow root AGENTS.md and `notes/verification.md` for scoped Make validation and
commit governance. Do not substitute manually chosen minimum tests for the plan.
Review OpenAPI compatibility when contracts change and keep pyproject.toml/uv.lock
synchronized when dependencies change. Test architecture and new-domain onboarding
are defined in `src/backend/TEST.md`. Record selected checks and justified omissions.

## 7) Database Migration Rules (Alembic)

- Alembic is used for database schema and migration management only.
- Alembic rules do not change or constrain the Router -> Service -> Repository -> DB application layering pattern.
- The current runtime bootstrap pattern (`create_all`) can be kept for local/dev initialization when needed.
- When schema history/versioned migration management is required, use Alembic revisions as the authoritative DB change log.
- If SQLAlchemy models/schema definitions are added/changed/removed, Alembic migration updates are mandatory.
- Standard workflow:

1. Update models
2. Create Alembic revision
3. Review and adjust migration script
4. Apply `upgrade`
5. Verify `downgrade` path

- Basic command examples (run in `src/backend`):
1. `alembic revision --autogenerate -m "describe-schema-change"`
2. `alembic upgrade head`
3. `alembic downgrade -1`

- Key locations:

1. Config: `src/backend/alembic.ini`
2. Env script: `src/backend/alembic/env.py`
3. Revision files: `src/backend/alembic/versions/*.py`

- Rules:

1. Revision message/file should clearly describe intent
2. Data migration logic must be idempotent when applicable
3. Validate downgrade feasibility for FK/index/unique changes
4. Revision id must follow `NNNN_snake_case`
5. Revision id length must be 32 characters or less
6. In shared/prod environments, treat migration failure as rollforward-first (default no downgrade)
7. Follow `src/backend/MIGRATION_ROLLFORWARD.md` for migration incident handling
8. Follow `src/backend/DB_BACKUP_RESTORE.md` for backup/restore operations

## 8) Completion Checklist

1. No business logic in routers
2. Service raises domain exceptions consistently
3. `responses=` declarations match actual propagated errors
4. Type hints follow built-in syntax conventions
5. Ruff checks and formatting pass
6. If DB changed, Alembic revision and upgrade verification are completed

## API Contract Baseline Maintenance

- After route/model changes, run root `make contract-export` to update the provider baseline. A frontend adopts new endpoints by updating its own snapshot/provenance and generated types in a child PR. Unused additive provider endpoints do not require a child type rewrite.
- `make contract-check` verifies export freshness and strict additive compatibility with the pinned consumer. Behavioral requirements are recorded in `contracts/README.md`.
- Routes using `get_current_user` must merge dependency errors with domain errors through `error_responses(..., auth="user")`; do not overwrite models sharing a status code.
- `app/http/openapi.py` publishes SSE data models and the existing INTERNAL_ERROR envelope. SSE bodies remain string streams; `x-sse-event-schema` references their JSON data model.
- Changing error envelopes, cookies, or refresh semantics requires an explicit behavior compatibility review and documentation update.

## Service Observation Decorator

Use `@observe_service("api_key.create")` from `app.http.observation` on
async service methods. API Key create/list/delete/status operations use it.
It emits one DEBUG completion log with a static operation name, outcome
(`success`, `error`, `cancelled`, or `aborted`), duration in milliseconds, and a
domain error code or `INTERNAL_ERROR`. Existing request context logging applies.
Detailed error logging remains owned by the global handler.

With `TRACING_ENABLED=true`, it creates a span under the active context, including
SQL/Redis child spans when their existing instrumentation is enabled. Startup must
configure the existing tracing provider/exporter. With tracing disabled, completion
logs require DEBUG logging. Span name and native timestamps provide the operation
and duration; only outcome and error code are custom span attributes. Successful
spans keep the default UNSET status. No new Prometheus metrics are introduced.

Never use request-derived operation names. The decorator does not capture arguments,
return values, exception messages, or stack traces; this restriction applies to this
decorator, not other instrumentation. It preserves results, exceptions, cancellation,
and function metadata. Span lifecycle uses `start_as_current_span`; telemetry errors
are not silently suppressed by this decorator.
Sync functions and async generators are rejected. Apply it at the service boundary,
not on FastAPI routes or SSE iterators. Success means the entire method returned,
including awaited event publication; it does not add transaction or delivery guarantees.

## Trace ID Correlation

Logs and `X-Trace-ID` use the valid active OpenTelemetry span's trace ID first.
The FastAPI instrumentor wraps user middleware, so the request context middleware
sees the server span. Inbound `traceparent` is handled by OTel's propagator; a
conflicting `X-Trace-ID` does not override an active span. Unsampled valid spans
still provide correlation IDs, although their traces may not be stored in Tempo.
When no valid span exists (including tracing-disabled/excluded requests), retain
the existing fallback: traceparent trace ID, X-Trace-ID, then a generated ID.
Fallback IDs are correlation values, not a promise that a trace exists in Tempo.
`X-Request-ID` behavior is unchanged. Log records also resolve the active span
when emitted, falling back to the request ContextVar. Queue log correlation is described below; OTel queue span propagation remains separate.

## Worker Log Correlation

Celery ContextTask binds task ID and trace ID through task_log_context and restores
context after execution. Tasks never borrow HTTP request IDs or a preceding task's
context. Mail retries retain the Celery task ID and propagated trace header. This
is log correlation, not OTel span propagation. See [Celery](CELERY.md) for execution
and failure semantics. The legacy RedisTaskQueueWorker has been removed.

## Global Exception Log Levels

`app/http/exception_handlers.py` owns severity for the global exception handlers:

- HTTP 5xx domain failures: ERROR, regardless of domain code.
- INVALID_CREDENTIALS, INVALID_TOKEN, ACCOUNT_LOCKED, INSUFFICIENT_ROLE,
  OAUTH_IDENTITY_CONFLICT, API_KEY_INVALID, API_KEY_USER_MISMATCH: WARNING.
- HTTP 429: WARNING.
- Other domain 4xx responses: INFO, including duplicate names/emails, missing resources,
  LOGIN_DISABLED, EMAIL_DISABLED, and EMAIL_NOT_VERIFIED.
- FastAPI handles HTTP exceptions and request validation failures.
- Unexpected non-domain exceptions retain ERROR with a stack trace.

This policy changes only severity. Response shapes and error codes are unchanged. Framework validation/HTTP handlers and OAuth redirect
logs retain their existing behavior. Mail/worker retry logging is outside this policy.
HTTP INFO/WARNING context visibility still follows the existing formatter policy.

## Mail and Worker Log Ownership

MailService records delivery attempts at DEBUG and SMTP completion at INFO with a
masked recipient. With raise_on_failure=True the worker owns failure handling.
Celery mail tasks log retry scheduling at WARNING and archival at ERROR, without
raw exception text or payloads. Task/trace IDs remain available. Task completion
must be distinguished from SMTP delivery success.

## OTLP Log Export

`LOGS_ENABLED=true` enables `log_export.setup_log_export()` during app creation.
It uses the standard OTel LoggingHandler from instrumentation-logging and a
BatchLogRecordProcessor with the existing OTLP endpoint/resource settings.
TRACING_ENABLED is independent. One handler is attached to uvicorn and, when it
does not propagate, uvicorn.access. Application loggers already propagate to
uvicorn. Do not attach it to the root logger (exporter diagnostics must not loop).
Console formatting remains separate; OTLP exports the message and structured
request_id, trace_id and task_id attributes from RequestContextFilter, even when
the console suppresses IDs at INFO. Native span context remains SDK-owned.
The provider registers its normal process-exit shutdown/flush hook; setup is
idempotent across repeated app creation. Batch queues are in memory and are not
a durable audit log. This does not collect other containers or arbitrary root
loggers. Existing error ownership, masking and LOG_LEVEL policies still apply.

## Automated Layer Boundaries

`make backend-architecture-check` parses application Python imports without loading
runtime settings or connecting to services. Root `make check` and change-scoped
backend verification run it; GitHub Actions are manual-only, not required status gates.

- Routers cannot import app.infrastructure.database, SQLAlchemy, SQLite/PostgreSQL drivers or databases.
- Keep HTTP validation in router models and domain checks in modules. Use cases must not import routers or Pydantic.
- Core, modules, use cases and utilities cannot import app.routers or app.main.
- Absolute and relative imports, aliases and nested imports are inspected.
  __import__/importlib.import_module calls are rejected in these layers.

This enforces explicit import boundaries, not arbitrary call-graph correctness.
Custom schema mixins are not inferred, so
prefer explicit schema imports or extend the checker with a documented rule.
Dependencies hidden behind wrappers/reflection still require review. Existing DI
through app.http.dependencies.authentication and DTO/Enum imports remain valid. No business logic is moved.

## API Key Notification Failure Policy

After a successful transaction commit, API Key create/delete/status operations use
`app.infrastructure.realtime.publisher.publish_user_notification`. Redis/OS/timeout delivery failures are
logged once at WARNING with user/event/error type only and do not change the
successful HTTP result. Publication is bounded to two seconds. Cancellation and
programming/serialization errors still propagate. Raw keys and payloads are not
logged. The strict publish_user_event path remains available for callers requiring
failure propagation. UI notifications are best-effort and have no replay/outbox
or durable delivery guarantee; clients must refetch on connection recovery.

## Authentication Email Presentation

Verification and password-reset mail share one inline, table-based 480px layout
with the frontend light palette, system fonts, compact headings, a rounded CTA and
neutral notice panel. Both languages retain plaintext alternatives and a visible
fallback link. Escape dynamic text/URLs in HTML attributes and content; preserve
raw URLs in plaintext. Locale sets the HTML language. No web fonts, scripts or
remote assets are required. SMTP/queued delivery and token semantics are unchanged.
Email clients may override colors or ignore rounded corners; the link remains usable.

## Operator role management

Assign roles to existing active accounts without adding a settings UI:

```sh
make user-role EMAIL=person@example.com ROLE=admin
make user-role EMAIL=person@example.com ROLE=user
```

This uses the backend environment (`src/backend/.env` and exported variables), not
`docker/.env`. For deployment, run inside the app container built with this command:

```sh
cd docker
docker compose exec app .venv/bin/python -m app.cli.manage_user_role --email person@example.com --role admin
```

Run only against the intended database after migrations. The command creates no accounts
or tables, accepts `user`/`manager`/`admin`, prints user ID and old/new roles, and rejects missing
or inactive users and demotion of the last active admin. Changes are serialized in
SQLite/PostgreSQL transactions. Each role change stores a transactional `role_change_audit` record alongside the operator receipt.
Authorization uses the new DB role on subsequent requests; reload account data for UI badges.
`LOGIN_ENABLED=false` rejects this command because startup provisions a bootstrap admin.
Profile account switching/add-account actions are hidden when login is disabled or unknown.
Same-email Google/GitHub/email recent accounts display once using the latest login method; existing local duplicates normalize on read.

## Admin user directory

`GET /api/v1/auth/admin/users` requires the current database role `admin` or `manager`.
Development bootstrap identities follow the same role check; production rejects them. Supports `page` (1+), `page_size` (1–100, default 20),
`search` (literal name/email substring, max 200), `role` and `is_active` filters.
Returns newest user IDs first with filtered total and global account counts.
Each user has identity, role, active/verified flags, signup time, login providers
and the latest successful login across linked identities (nullable if never recorded).
Active means account enabled, not currently online. IPs, user agents, passwords,
tokens and provider identifiers are excluded. This read-only snapshot is not a full
login audit/history or live-presence feed. No role changes are exposed through this API.

## Shared list rules

Use the shared query annotations and `PageResponse` for new offset list endpoints. Follow [search and pagination](../../notes/collections.md) for validation, literal search, ordering, totals and frontend usage. Existing API-key full-list pagination remains an explicit compatibility exception pending a separate contract migration.

## Standalone Celery

Follow [Celery setup and mail queue migration](CELERY.md). Mail execution now runs
outside the API and a worker is required when email is enabled. Beat is required for lifecycle notification recovery. Migration 0011 adds the encrypted mail outbox.

## Account activation and deletion

Verified email activation and first OAuth account creation publish a localized welcome
message through the existing Celery mail task (24-hour delivery lifetime). Repeat login,
OAuth linking and verification-token replay do not enqueue greetings. Email-disabled
instances send no mail. A greeting publication failure is logged without undoing account
activation; there is no transactional outbox/automatic publication recovery. SMTP retry
and ambiguous-delivery duplicate limitations remain those documented in CELERY.md.

`DELETE /auth/me` requires a bearer session and matching email confirmation, then deletes
the user, credentials, OAuth identities and API keys in one DB transaction. It serializes
with operator role changes and refuses deletion of the last active administrator. Refresh
and one-time token indexes are removed and cookies cleared; a Redis cleanup failure is
logged, while the missing DB principal still rejects all authentication and token use.
Migration 0007 enables SQLite AUTOINCREMENT to prevent deleted JWT subjects being reused;
PostgreSQL already uses a sequence. Apply migrations before serving account deletion.
No schema downgrade is needed for normal rollback; old app versions tolerate this option.

Deletion proof: `POST /auth/me/deletion-code` queues a six-digit code only to the current
account's registered address through the existing Celery mail task. `DELETE /auth/me`
requires `{email, code}`. A code is user-bound, stored as an HMAC, valid for ten minutes
and consumed once using Redis WATCH/MULTI. Resending replaces the previous code; requests
are limited to one per minute and five per hour. Five incorrect attempts block proof
and issuance for the remainder of the ten-minute attempt window; resending does not
reset that budget. Redis/mail outages fail closed. EMAIL_ENABLED=false offers no bypass.
The confirmation is a deletion-specific proof, separate from signup/reset tokens;
receiving/opening the email itself cannot delete the account.

Deletion code emails reuse the shared branded HTML shell and warning panel. The code replaces the CTA; code mail never includes an action or fallback link. Plaintext remains available.

Email brand defaults to B4A; EMAIL_BRAND_NAME overrides it for generated services. Recreate workers after changing mail branding or templates.

Signup verification token lookup and deletion are one Redis WATCH/MULTI transaction, so concurrent consumers cannot both activate the account. Resend still invalidates older tokens; Celery only delivers messages and does not verify tokens.

## Billing foundation

Bearer or application API-key authenticated Stripe-hosted card/Link setup uses the billing account workflow and Billing module.
Stripe owns registration state; signed webhooks and Beat reconcile stored subscription snapshots.
See [configuration, ownership, retries and limitations](../../notes/billing.md).

When Stripe is enabled, lifespan must await `startup.initialize_billing()` before migrations
and serving requests. Invalid configuration or a failed bounded read-only Checkout
probe aborts startup; disabled Stripe performs no external I/O. See the billing guide
for permission coverage and sanitized failure behavior.

Subscription Checkout uses configured recurring Price IDs and durable per-customer reservations (migration 0009). Subscription reads use DB snapshots; mutations verify current Stripe state. No tier-specific application entitlement enforcement exists. Follow the billing guide for request ownership, duplicate prevention, bounded retries and account-deletion reconciliation.

Runtime modes and the manager directory permission follow [runtime modes and roles](../../notes/runtime-modes-rbac.md). This supersedes the two-role/bootstrap promotion descriptions above: dedicated bootstrap identities only, no normal-account promotion, production authentication required, and CLI changes include transactional audit records.


Subscription-start, plan-change and account-deleted mail use migration 0011 encrypted outbox. Deletion notice commits with deletion. One Celery Beat scans every minute; existing auth/welcome mail policy remains unchanged. See [billing setup](../../notes/billing.md) for webhook activation, retention, key rotation and duplicate-delivery limitations.

Uvicorn access logging excludes the exact `/metrics` path (including query strings). Metric collection and application/error diagnostics remain enabled.

Development login-free `/config` responses mint fresh short-lived bootstrap tokens and use `Cache-Control: no-store`; startup tokens are never reused after expiry.

Subscription persistence and webhook/Beat reconciliation: see the billing guide, migrations 0012–0013.

Run `make db-current` from the repository root to inspect the configured database revision, and `make db-migrate` to upgrade it to head. Both run in src/backend and use its current environment; they do not start the API or initialize external integrations.


Keyboard shortcuts are stored in the account profile via GET/PATCH /auth/me, using the existing auth snapshot and mutation path. Guests use defaults with editing disabled. Only successful writes replace active keys; failures keep the last confirmed bindings. Null resets both actions, omission preserves them. Legacy browser preferences are ignored and never automatically imported into an account. Reload/login and desktop auth recovery refresh settings; changes are not pushed to already-open clients. No new store, poller or background task is introduced.

Migration 0014 adds nullable users.keyboard_shortcuts JSON. Validation bounds key lengths/action names and rejects conflicts across Mac/Windows modifier mappings. /config reads the current bootstrap profile so login-free reloads do not restore stale startup preferences. Run make db-migrate before rollout.

## Object storage

Use the provider-neutral `infrastructure/object_storage/` interface through the request-scoped
`request_storage` binding in infrastructure adapters. `OBJECT_STORAGE_PROVIDER=local|s3|r2|supabase` selects
local I/O or shared S3 transport; the app lifespan owns its client. Follow the
[storage guide](../../notes/object-storage.md) for settings, private access, bounded
I/O, persistence and provider limitations. This foundation does not change profile
photo storage or introduce a file API. Keep image policy and DB/cleanup orchestration
in domain services, not storage providers.

Profile photo integration uses migration 0015 and authenticated binary PUT/GET/DELETE
`/auth/me/photo`. The domain validates/normalizes pixels, stores unique keys, uses DB
compare-and-swap and compensating cleanup; no automatic local fallback exists. Legacy
PATCH photo writes are rejected while existing photo display stays compatible. Follow
[photo lifecycle and failure policy](../../notes/object-storage.md#profile-photo-integration).

## Startup and shutdown console

`STARTUP_DISPLAY=auto` renders an English B4A banner and live service table in
interactive terminals. The header shows APP_MODE and LOGIN_ENABLED (Bootstrap
session when login is disabled). Stack names come from the active settings; enablement and
check evidence remain separate. OAuth is Configured, SMTP without a connection
probe is Configured (Connection check skipped), disabled integrations are Not
checked, and unreached services after a failure are Not run. Database Ready means
migration and initialization completed, not an ongoing health guarantee.

Shutdown uses a matching cleanup table for Database, Cache and Storage. Closed is
reported only after the corresponding await succeeds; a lazy Redis client that
was never opened is Not opened. Cleanup attempts Redis and storage even if database
disposal fails. `B4A · Bye!!` appears only after successful normal lifespan exit.
No farewell is printed after startup/cleanup failure or forced process termination.

Redirected/container output retains a static banner and final lifecycle panels.
Narrow/dumb terminals and recognized multi-worker CLI/env configurations use
plain lifecycle records. Use `STARTUP_DISPLAY=plain` explicitly
for programmatically configured multiple workers sharing a terminal. `off` restores
original lifecycle logging; WARNING and higher log levels do not print the display.
`NO_COLOR` disables color while retaining terminal updates. Uvicorn reload supervisor
messages stay visible, and each new application process runs its own checks.

The presentation filters only console handlers: original application and Uvicorn
records remain available to OTLP/file handlers. Warnings/errors remain visible;
HTTP access logging is unchanged. Do not put connection URLs, credentials or raw
provider exceptions in the table. See [lifecycle display](../../notes/startup-display.md).

Cache now performs a bounded five-second Redis PING during startup, including fresh
evidence for an existing client. Redis · In-memory denotes FakeRedis. Failure aborts
startup and releases acquired clients; no DB engine is created merely for cleanup.
Celery worker availability is not probed by this display.

Uvicorn console access lines use local HH:MM:SS, method, full path/query and status,
without the INFO prefix, client ephemeral port or HTTP version. Only successful 2xx
OPTIONS are suppressed on console handlers; failed preflights and actual requests
remain. File/OTLP handlers receive original records. Exact /metrics filtering is
unchanged. Do not change CORS behavior or drop original records to reduce console noise.

Console application/server messages use matching HH:MM:SS and aligned level columns,
with source tags for DEBUG/errors (all levels in DEBUG mode). Keep the existing
request/trace/task correlation policy and exception tracebacks. Color follows the
handler stream and NO_COLOR; preserve caller-owned file formatters and raw records.

Console HTTP methods have distinct terminal colors, timestamps are gray and API
paths bright blue. Pad visible fields before applying ANSI styles so terminal and
plain outputs align identically. NO_COLOR and redirected streams remain uncolored.

Severity labels and message bodies use separate 256-color palettes from HTTP
methods and status/structural fields. INFO is violet with a lavender message;
WARNING orange, ERROR rose, DEBUG sand and CRITICAL white on burgundy. Each label
is bold; other bodies use softer related tints. Keep named foreground RGB values
unique and preserve original records, plain output and tracebacks when styling copies.

Billing ownership, replay/recovery and mail boundaries are recorded in the [issue #93 audit](../../notes/billing-audit-93.md).

Lifecycle mail uses the existing `NotificationQueue` wake-up and encrypted outbox. See [delivery and operator recovery](../../notes/lifecycle-mail.md); no cross-account mail HTTP role is granted.

Personal profile fields and email-code password changes follow [account/profile](../../notes/account-profile.md). Apply migration 0016 before rollout; code verification reuses deletion challenge mechanics with separate purpose keys.

Cookie refresh uses session-bound CSRF proofs; see [CSRF protection](../../notes/csrf.md).
