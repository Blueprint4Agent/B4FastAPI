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

See the [current request flow and module layout](../../notes/architecture.md).

## Directory responsibilities

- `app/common/` holds shared contracts. Each shared resource lives beside its implementation in `app/infrastructure/<resource>/provider.py`.
  Shared and module-specific `infrastructure/` directories own external library calls.
- Keep all module package initializers empty. Group related modules under `admin/`, `auth/`, `user/`,
  `billing/` and `notification/` for navigation only. Each leaf owns its `interface.py`,
  `module.py` and any required policy, repository and adapter files.
  Never import a sibling, including its public interface, even within a group.
  Coordinate modules in use cases. Group-local `common/` cannot import leaves.
  See the [module layout guide](../../notes/architecture.md#finding-an-implementation).
  For example, credentials require `CredentialRepository` and `PasswordHasher`. Each implementation
  inherits its `Protocol` directly. No registration list is needed.
- On first use, `app/injection.py` discovers implementations in module files, module and query infrastructure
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
  and entities. Routers, use cases and domain code do not read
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
7. `app/workers/` runs workers. Mail workers validate queue payloads, schedule Celery retries
   and pass delivery decisions to `MailModule`. Mail owns expiry,
   retry limits, delivery and failure archival. `app/modules/notification/mail/infrastructure/` builds jobs and `notification/common/infrastructure/` renders mail.
8. Do not scatter direct `os.getenv(...)` usage across routers/use cases/modules

- Shared resources and lifespan
1. `app/infrastructure/database/` owns the ORM base, engine, session factory and migration runner.
2. `app/infrastructure/redis/` opens one verified client lazily and releases failed connections.
3. `app/infrastructure/database/provider.py` and `app/infrastructure/redis/provider.py` bind shared resources. Reuse them in adapters,
   workers and commands. Sessions are separate per operation. Shared infrastructure cannot
   import modules, use cases or app.main.
4. `app/main.py` orchestrates startup and cleanup. Close Redis even when database
   disposal fails. Keep the bootstrap account on the individual FastAPI application's state.

- `app/modules/<domain>/infrastructure/schema.py`
1. Module infrastructure owns SQLAlchemy tables and domain-specific queries. Alembic registers each schema explicitly. User owns the users and role audit tables. Identity, Credential and API Key each own their tables and use foreign keys with cascading deletes.
2. Profile photo persistence maps only the required user columns locally. Keep revision checks and ambiguous write recovery. Do not import another module's repository.
3. Account owns the user lifecycle and bootstrap. Profile owns editable settings. Directory owns contact projections, operator roles and role audit. Use cases combine profile fields with password presence and provider names. Development bootstrap writes the account, login identity and welcome message in one transaction. Operator role changes retain the last-admin lock and audit.
4. Declare Pydantic models above the endpoints that use them. Group shared HTTP models in `app/routers/common/` by requests, responses (including `PageResponse`) and shared field types. The user domain owns the profile location catalog, license and validation policy. The architecture check rejects imports from the retired services and models packages.

Keep local values in their owning domain and shared group values under the group’s `common/`, as in `auth/credential/domain/password.py` and `user/common/domain/nickname.py`. Reserve `common/domain` for values whose rules are shared by multiple modules. User, Identity and Billing validate addresses with the `Email` value in `common/domain` before registration, lookup or payment provider calls. Credential uses the same `Password` policy on signup, login, change and reset. A policy violation returns 422 before digest verification. Account and Profile share Nickname validation. Profile validates locations. Pydantic validates field lengths, collection bounds and code formats before calling the use case. EmailInput builds a shared Email once. Account and billing inputs carry it to the owning module and email repositories unwrap it for SQL. Billing alone trims email whitespace. The HTTP handler returns 422 errors with type, location and message, omitting submitted values and exception context.

Domain values enforce input rules for direct module calls and HTTP requests. Profile validates RegionCode and KeyboardShortcuts, including conflicts after resolving platform modifiers. VerificationCode preserves leading zeros and accepts six ASCII digits. InquirySubject and InquiryBody trim input before checking length. Billing validates Address before opening a payment session. HTTP models describe these constraints for OpenAPI and handle request structure.

- `app/routers/`

Mount the version prefix in `main.py`. Register endpoint routers in `routers/v1/router.py`
under their public URL groups. Keep package initializers empty. Map each endpoint file
to its allowed use-case package in `ROUTE_WORKFLOWS` in the architecture checker.

1. HTTP transport layer only (request parsing, response mapping, status/response declarations)
2. Decorate the handler with `@inject` below the route decorator. Declare a keyword-only
   use case, create its Input from the request and call `await operation.execute(data)`.
   Keep request and response schemas local. Inherit JSON request models from `RequestModel` to reject unknown fields. Declare named response models for JSON acknowledgements. Pass public error codes to
   `error_responses` on the route. Do not add a forwarding action.
   HTTP dependencies and redirect destinations can use dedicated helpers.
3. Keep business orchestration in use cases. In `app/routers/v1/`, every top-level
   function must be a public endpoint decorated on a local `APIRouter`. This applies
   to sync and async functions. Request validators and model methods stay on their classes.
4. Place router-specific shared helpers in `app/routers/common/`. Keep imports explicit
   in the architecture checker. Only the OAuth router imports `urls.oauth_callback_uri`.
   Pass the provider string so the helper stays independent of endpoint types.
   Declare the public JSON schema with `response_model` and annotate the handler
   with the concrete model it returns. Inherit from `ResponseModel` in
   `routers/common/responses.py` to read mappings and attributes. Call
   `Model.model_validate(output)` or select the wrapped payload, such as
   `Model.model_validate(output.result)`. Use `validation_alias` on the public
   field when the internal name differs. Test that fields used only after commit
   stay private. Keep message construction, URL generation and redirects in HTTP.
5. Use `Depends(no_store)` at router level when every endpoint needs it, or on
   individual routes in mixed groups. Streaming and binary responses set their own headers.

- `app/usecases/` and `app/modules/`
1. Use case constructors declare public module or query interfaces. Modules enforce policy and use their own repository or adapter ports.
2. The admin router exposes status and two demo reads. The status module receives a system probe. The demo module owns caching, public projections and aliases. The probe reads request-scoped storage and shared health checks.
3. For the public demo, Directory and Identity read separate projections in one transaction. The demo policy masks identifiers, rounds dates to UTC days and removes connection addresses before caching. Only aliases are searchable.
4. Concurrent reads share a 30-second snapshot per process. Check demo access before and after loading. Clear snapshots at startup and shutdown.

- `app/http/responses/cookies.py` owns refresh cookie names, settings and cleanup.
  Place `@with_refresh_cookies` between the route decorator and `@inject` on login,
  refresh and the OAuth callback. Session storage and cookie expiry use the same
  `remember_me` output. Login and refresh return `RefreshSession` so the decorator
  can read session fields before FastAPI filters the JSON response.
  OAuth pairs its success redirect and output in `RefreshRedirect`. Plain failure
  redirects and exceptions issue no cookies. Leave the form token endpoint undecorated.
  Apply `@clear_refresh_cookies` above `@inject` on logout and account deletion.
  It supplies the response and expires the cookies only after the operation succeeds.
  The reader in `dependencies/cookies.py` shares only `refresh_cookie_names`.
- `app/cli/` contains role management, notification recovery and OpenAPI export commands.

- `app/usecases/startup/` and `app/modules/billing/operations/`
1. Startup validates the billing configuration, verifies read access and checks the configured portal and prices before migrations. The provider adapter handles disabled mode, transport cleanup and sanitized startup failures.
2. GetStatus gathers system observations and a cached billing connection check concurrently. Billing operations owns configuration and startup checks. Catalog owns plan listing. Both probes read at most one Checkout session. The status check skips portal and price checks.

- `app/usecases/billing_webhook/`
1. Billing limits streamed input to 256 KiB, verifies the signature and mode, and resolves the owner ID. The directory module looks up the active recipient before any subscription refresh.
2. Refresh from the provider even when mail is disabled. Only confirmed changes create inbox entries and optional outbox mail. Preserve delivery keys across retries and publish inbox changes only for new entries.

- `app/usecases/billing_invoices/` and `app/usecases/billing_portal/`
1. Billing checks the customer and mode on the invoice cursor, every returned invoice and invoice details. An unmapped customer has an empty list.
2. Startup and session creation share portal configuration validation. The server controls the customer, return URL and retry key. Subscription changes and cancellations stay in the subscription workflow.

- `app/usecases/billing_subscription/` and `app/modules/billing/`
1. The subscription router uses four use cases for reading the current plan, starting checkout, checking its status and changing plans. Checkout retries share a durable reservation per customer and mode.
2. Read the stored snapshot first. On a miss, lock the customer and check again. Webhook and scheduled reconciliation callers use `sync_subscription` to refresh from the provider under the same lock.
3. The subscription entity checks the version and renewal cutoff and chooses cancellation, resumption, immediate upgrade or a scheduled change. Only an unmodified schedule with the expected ID and customer can be recovered. Verify the reconstructed version before replaying the original creation key and check the returned identity again. After a change conflict, release the lock before refreshing the snapshot. Failed refreshes preserve the previous state.
4. Celery calls the `reconcile_subscriptions` use case. Billing selects the batch policy and isolates each refresh. Its repository queries only customers in the configured mode.

- `app/usecases/billing_account/` and `app/modules/billing/`
1. Hosted setup, native card registration, payment methods and customer profiles use eight use cases. The authenticated user determines the customer. The module checks ownership, mode, registration status and the subscription default before removal.
2. The SQL adapter commits the retry identity before provider calls, then binds the customer once. Changes use the same customer row lock as subscription management. Both billing tables are mapped in module infrastructure.

- `app/usecases/billing_catalog/` and `app/modules/billing/`
1. The catalog router invokes GetConfig and ListPlans through separate operations and catalog interfaces. Both require authentication and disable caching. Disabled or invalid configuration produces an empty catalog without opening a payment session.
2. Billing validates prices against the configured currency, mode and recurring terms. Startup, checkout and plan changes share this policy.
3. Inject `PaymentProvider` and use `PaymentSession` operations. The active adapter in `billing/common/infrastructure/stripe/` owns SDK configuration, request construction, client cleanup, error translation, signed event parsing and payment link checks. Return typed results from `billing/common/domain/records.py`. Keep ownership, subscription eligibility and notification decisions in their policies.
4. HTTP path and cursor constraints and the signature header come from `BillingInputs` at startup. Keep provider patterns out of routers. Preserve the legacy admin status key for API compatibility.

- `app/usecases/inquiry/` and `app/modules/inquiry/`
1. User resolves requester contacts in a batch and supplies active administrator IDs. Inquiry owns thread access, duplicate requests, reply limits and notification recipients.
2. Inquiry changes and Inbox items share one transaction. Only committed changes trigger realtime updates.

- `app/usecases/inbox/` and `app/modules/notification/inbox/`
1. Inbox routes declare their own request and response types and call inbox use cases.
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

## Relational persistence boundary (required)

- Use cases, module logic, routers and authentication dependencies must not acquire/accept DB sessions or execute relational
  CRUD/transaction methods (`add`, `get`, `execute`, `scalar`, `scalars`, `delete`,
  `flush`, `refresh`, `commit`, `rollback`, `begin`). Importing session factories,
  SQL/query builders, SQLAlchemy exceptions, or database drivers into these layers is
  prohibited for those operations, including through helpers or aliases.
- Put SQL predicates, joins, ordering, paging, locks and ORM persistence assignments
  in module repositories. Read-only projections may use query repositories as specified below. Modules consume
  results; do not move query code into a module helper to evade the rule.
- Use `@transactional` on the use case method for atomic workflows and keep direct DB operations inside persistence adapters. A repository-owned locking context may
  span a provider call when required for consistency, but must never expose its DB
  session; snapshot assignments also belong to repository methods. Preserve atomic
  deletion/outbox writes, compare-and-swap and ambiguous-commit compensation.
- Repository error translation must preserve existing domain codes and causal
  chains. A module may use a storage-independent repository error when it must
  decide compensation; a failed commit is not proof of rollback.
- Use cases orchestrate module operations. Modules own business policy. Repositories may enforce
  transactional invariants, ownership predicates and atomic multi-table operations;
  they must not call use cases, send mail, publish realtime events or call providers.
- Redis operations are outside this relational boundary. Infrastructure health
  probes live in infrastructure/observability; admin engine metadata inspection is not relational CRUD.
- Review these rules manually before implementation and completion. Existing
  `backend-architecture-check` checks imports and common query write calls.
  Passing it does not establish full compliance with the persistence policy.

### Read-only query boundary

- For cross-module projections use `app/queries/<group>/<purpose>/`. Keep initializers empty.
  Define a `*QueryRepository` Protocol in `interface.py`, typed results in `model.py` and
  its direct implementation in `infrastructure/repository.py`. Define the public
  `*QueryFailed` error in the interface when needed and translate SQL errors in the adapter. See the
  [user directory example](../../notes/architecture.md#read-only-queries).
- Only use cases consume public query interfaces and models. Routers, modules,
  other queries and workers cannot call a query directly. Keep guards at the
  request boundary and recheck write eligibility in the owning module.
- Only the SQL adapter may import the schema classes granted to its component in
  `QUERY_SCHEMAS`. Select explicit public columns. Never import module logic,
  repositories, external clients or other query implementations.
- Use `CurrentSession` inside a transactional use case. Do not open a new session,
  lock rows, mutate ORM state, run DML, manage transactions or return ORM entities.
  The checker restricts imports and flags common write methods. Review SQL, field
  exposure and call paths manually because these checks cannot prove read-only behavior.

### Modular auth workflows

For API keys, OAuth login, signup, email verification and resend, password login (both transports),
password change and recovery, account code requests and checks, account deletion, session refresh, logout and account token cleanup, use this
specialization of the repository boundary. Other paths still follow the existing rules.

- Module interfaces expose typed contracts and shared domain values. User returns UserInfo.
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
  For password changes and account deletion, Verification supplies a `CodeWindow`
  with `expires_in` and `retry_after` in seconds. The request use cases expose those
  fields alongside the recipient details needed after commit. The HTTP response
  model publishes only the two timing fields.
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
- Import `transactional` from `app.injection` and decorate the asynchronous use case
  `execute(self, data)` method. Call `await operation.execute(data)` once. The decorator
  checks `before_execute` before opening a session. Use it for access checks that
  must precede DB work. Returning an output skips both the transaction and its hook.
  Keep transaction providers out of routers and use cases.
  SQL repositories use the injected current session inside the scope. The infrastructure
  resets that session before the decorator calls `after_commit(data, result)`.
  See [transaction scope](../../notes/architecture.md#transaction-scope).
- Each module owns its protocols and implementations. SQL adapters reuse only their
  own existing mapped row. Redis adapters request the shared client lazily.
  The mail adapter uses the existing queue. Never register a new pool in a module.
- The infrastructure transaction executor owns begin, rollback and commit for these
  adapters. Signup creates user, credential, identity and welcome inbox item atomically.
  The decorator runs verification mail work and login session storage only after commit.
  These external actions cannot roll back the database.
- Use cases orchestrate public operations. AccountModule.get_by_id checks existence and
  calls the entity's active-state check before returning UserInfo. Login validates the
  password before checking email verification and counts missing/inactive accounts as failures.
  Registration and Password apply their domain policies even outside HTTP.
- Password change and reset bind a protected user lookup. Change prepares a conditional update,
  consumes the code, revokes renewal and applies the update in the same transaction.
  If the database fails later, proof consumption and revocation are not reversed.
- Router exception handlers map module errors to existing auth responses. The architecture check
  restricts imports and prohibits error handling in use cases. Review actual SQL and
  side-effect ordering manually.

## Router/use case interface review (required)

Review responsibility violations separately from consistency conventions. A utility
call or framework type alone is not evidence that a new module is needed.

### Required responsibility boundaries

- Review all route entry points, including handlers in `app/main.py`. Business
  workflows that combine user lookup, authentication/session issuance or provider
  decisions belong in use cases. Handlers parse and render HTTP.
- Routers may directly use pure technical/transport utilities: random session ID
  generation, cookie decorators, language/header parsing, URL construction,
  and error-response builders. Do not add forwarding layers just to wrap these.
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
- Cross-module workflows use public module interfaces or shared technical
  utilities/adapters. Do not call another module's private methods/provider client.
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
  metadata describe the same policy. Do not introduce new modules or result DTOs just
  to remove duplicate literals, or conflate independent policy values.
- In reviews, distinguish confirmed responsibility violations, consistency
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
4. Modules use their repositories. A use case can also call a read-only query. Transaction infrastructure manages the shared session.
5. The module or query returns its typed result. Domain failures propagate to the HTTP boundary.
6. Router/global handlers map the result or error to the HTTP response.

Routers should not shortcut this loop by embedding use case orchestration, direct DB policy, or ad hoc error response construction.

### 0.5.2) Domain Event Loop

When a backend change should be reflected outside the immediate HTTP response, use the domain event loop:

1. A module completes a state-changing domain action.
2. After commit the workflow publishes a typed domain event through the realtime broker path.
3. Realtime transport serializes and streams the event.
4. Frontend realtime hooks consume the event and refresh or update affected state.

Do not publish transport-specific events directly from routers. Keep event names and payloads domain-scoped and typed under `app/modules/<domain>/domain/events.py`.

### 0.5.3) Background Task Loop

Use the background task loop for work that is slow, retryable, or not required to complete before the HTTP response:

1. The notification workflow enqueues a task with the minimum required payload.
2. Workers invoke the delivery use case to execute the side effect.
3. Failures are logged and normalized at the worker/use case boundary.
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
  format-check, architecture, tests and contracts. Follow `notes/development.md`;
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
- Public functions, including router handlers, module and use case methods, must
  declare return types. Keep a meaningful protocol when a decorator needs it.
  Router annotations must describe the returned value. Avoid `object`, `Any`
  and imports of internal use case outputs. Annotate streams, redirects and
  empty returns explicitly.
- Private module methods should also declare types whenever practical.

## Dependency direction

Routers call use case classes in their own boundary. Use cases coordinate public module
and query interfaces. A module owns its repository and never imports another module's repository.
See [request boundaries](../../notes/architecture.md) for list contracts and pagination.

## 4) Exception Modeling Rules (Required)

- Define exceptions in each module’s `exceptions.py` using `DomainError` from `app/common/exceptions.py`.
- Define each code's HTTP status, default message and OpenAPI group in `HTTP_ERRORS` in `http/exception_handlers.py`.
- Keep use cases independent of HTTP error codes. Routes declare client-visible failures.
  The HTTP layer derives authentication errors from FastAPI dependencies and documents unexpected
  failures as INTERNAL_ERROR. Preserve mapped failures used for client translations.
- The global handler renders the response directly by code. Use a safe `public_message` only for variants sharing a code. Unmapped codes return a sanitized 500 response.

- Router propagation rules:

1. Route decorator `responses=` must describe known public failures. Do not enumerate implementation exceptions
2. Do not hard-code raw status numbers such as `400/401/500` in route decorators
3. Do not wrap use case calls in `try/except` just to convert domain exceptions
4. For redirect-driven endpoints (for example OAuth callback), do not document JSON domain error models in `responses=` when runtime behavior returns redirects for failure paths
5. Keep route decorator response contracts aligned with actual transport behavior (JSON vs redirect) before OpenAPI generation
6. Routers may catch domain exceptions only for transport-specific side effects, such as redirect failure contracts or clearing cookies before re-raising

- Domain error rules:

1. Repositories catch SQLAlchemy/driver failures and translate database details into existing domain exceptions or an explicit repository error contract
2. Modules may handle repository errors for workflow/compensation and translate other provider failures into domain exceptions; never catch SQLAlchemy errors or inspect constraint names/error.orig here
3. `app/http/exception_handlers.py` converts `DomainError` instances to HTTP JSON responses through the global exception handler

## 5) Exception Handling and Logging Pattern

- Responsibility split:

1. Repositories normalize database failure causes; modules own business recovery and other provider failure mapping
2. `app/http/exception_handlers.py` maps domain errors to HTTP and sets the stable error code on request state
3. Routers handle only endpoint-specific transport behavior

- HTTP logs belong to [request middleware](#http-operation-observation).
  Routers, use cases, modules and their adapters must not import loggers or
  observation decorators. Preserve causes when translating failures. Keep recovery
  and retry state in the owning workflow when an HTTP outcome cannot express it.

## 6) Mandatory Pre-Commit Checks

Follow root AGENTS.md and `notes/development.md` for scoped Make validation and
commit governance. Do not substitute manually chosen minimum tests for the plan.
Review OpenAPI compatibility when contracts change and keep pyproject.toml/uv.lock
synchronized when dependencies change. Test architecture and new-domain onboarding
are defined in `src/backend/TEST.md`. Record selected checks and justified omissions.

## 7) Database Migration Rules (Alembic)

- Alembic is used for database schema and migration management only.
- Alembic rules do not change or constrain the Router -> Use case -> Module -> Repository -> DB application layering pattern.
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
7. Follow `src/backend/DB_BACKUP_RESTORE.md` for migration incident handling
8. Follow `src/backend/DB_BACKUP_RESTORE.md` for backup/restore operations

## 8) Completion Checklist

1. No business logic in routers
2. Module raises domain exceptions consistently
3. `responses=` declarations match actual propagated errors
4. Type hints follow built-in syntax conventions
5. Ruff checks and formatting pass
6. If DB changed, Alembic revision and upgrade verification are completed

## API Contract Baseline Maintenance

- After route/model changes, run root `make contract-export` to update the provider baseline. A frontend adopts new endpoints by updating its own snapshot/provenance and generated types in a child PR. Unused additive provider endpoints do not require a child type rewrite.
- `make contract-check` verifies export freshness and strict additive compatibility with the pinned consumer. Behavioral requirements are recorded in `notes/contracts.md`.
- Declare authentication once with `CurrentUser`, `SessionUser`, `AdminUser` or `DirectoryUser`.
  OpenAPI registration walks nested dependencies and merges their errors with explicit
  business failures. Omit `responses` for authentication-only cases. The existing
  `client_api_key` flag preserves legacy response models for the pinned client only.
- `app/http/openapi.py` publishes SSE data models and the existing INTERNAL_ERROR envelope. SSE bodies remain string streams; `x-sse-event-schema` references their JSON data model.
- Changing error envelopes, cookies, or refresh semantics requires an explicit behavior compatibility review and documentation update.

## HTTP operation observation

The ASGI RequestLoggingMiddleware in `app/http/middleware.py` records one access
summary at response start, including for SSE. Duration measures time to headers.
Failures before headers are recorded as 500 and re-raised. Later stream failures
cannot change the recorded HTTP status. With `LOG_LEVEL=DEBUG`, the request summary includes the innermost available
application file, line and function, following explicit exception causes. Framework
validation may have no application frame. Other levels omit this location and
suppress Uvicorn's ASGI exception traceback. Debug server diagnostics may include
the full traceback. Do not enable DEBUG for production traffic.

The access logger includes method, route template, endpoint name, status, elapsed
milliseconds and any mapped domain error code. Unmatched requests use a fixed
label. Never log raw URLs, path values, bodies, cookies or credentials. The Uvicorn
access filter drops native duplicate records before console or OTLP export.
Metrics are excluded. Successful preflights stay out of the console.
FastAPI instrumentation provides the HTTP server span. SQL and Redis spans retain
their existing instrumentation. No per-handler child span is created.

## Contained failures

A module or adapter that handles a failure locally can call
`report_error(exc, code="SESSION_CLEANUP_FAILED")` from `app.common.logging`.
Use a fixed code from the shared level map. A condition without an exception
can use the code alone. Unknown codes are replaced with `INTERNAL_ERROR`.
Only DEBUG adds the application location and exception class. Never pass
identifiers, payloads, provider messages or user data.

- ERROR covers failed account cleanup, welcome mail publication, exhausted
  outbox delivery and conflicting active subscriptions.
- WARNING covers photo cleanup or compensation, outbox wake-up and retry,
  realtime publication and invalid event payloads.
- OAuth provider redirects retain HTTP 307 and carry one sanitized warning
  code in the access log.
- Propagated transaction and post-commit failures are recorded by the HTTP
  or worker boundary. A rollback alone is not a separate failure. Do not
  report the same failure before re-raising it or returning it to a worker
  that already owns the report.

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
is log correlation, not OTel span propagation. See [Celery](../../notes/infrastructure.md) for execution
and failure semantics. The legacy RedisTaskQueueWorker has been removed.

## Global Exception Log Levels

RequestLoggingMiddleware selects the access level from the response and mapped code:

- HTTP 5xx domain failures: ERROR, regardless of domain code.
- INVALID_CREDENTIALS, INVALID_TOKEN, ACCOUNT_LOCKED, INSUFFICIENT_ROLE,
  OAUTH_IDENTITY_CONFLICT, API_KEY_INVALID, API_KEY_USER_MISMATCH: WARNING.
- HTTP 429: WARNING.
- Other domain 4xx responses: INFO, including duplicate names/emails, missing resources,
  LOGIN_DISABLED, EMAIL_DISABLED, and EMAIL_NOT_VERIFIED.
- FastAPI handles HTTP exceptions and request validation failures.
- Other responses: INFO. Redirects keep their wire status. Provider-supplied
  OAuth query values are never copied into the access log.

## Mail and Worker Log Ownership

Delivery and queue adapters do not emit individual recipient or completion logs.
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

- Routers cannot import modules, queries, infrastructure, SQLAlchemy, SQLite/PostgreSQL drivers or databases.
- Keep HTTP validation in router models and domain checks in modules. Use cases must not import routers or Pydantic.
- Workers, modules, queries and use cases cannot import app.routers or app.main.
- Absolute and relative imports, aliases and nested imports are inspected.
  __import__/importlib.import_module calls are rejected in these layers.

This enforces explicit import boundaries, not arbitrary call-graph correctness.
Custom schema mixins are not inferred, so
prefer explicit schema imports or extend the checker with a documented rule.
Dependencies hidden behind wrappers/reflection still require review. Existing DI
through app.http.dependencies.authentication and DTO/Enum imports remain valid. No business logic is moved.

## API Key Notification Failure Policy

After a successful transaction commit, API Key create/delete/status operations use
`app.infrastructure.realtime.publisher.publish_user_notification`. Redis/OS/timeout delivery failures emit one `REALTIME_PUBLISH_FAILED` warning and do not change the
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
ListUsers delegates to UserDirectoryQueryRepository and returns newest user IDs first with filtered total and global account counts.
Each user has identity, role, active/verified flags, signup time, login providers
and the latest successful login across linked identities (nullable if never recorded).
Active means account enabled, not currently online. IPs, user agents, passwords,
tokens and provider identifiers are excluded. This read-only snapshot is not a full
login audit/history or live-presence feed. No role changes are exposed through this API.

## Operational guides

- [Accounts and permissions](../../notes/authentication.md)
- [Billing and subscription state](../../notes/billing.md)
- [Mail, workers and object storage](../../notes/infrastructure.md)
- [Deployment and startup](../../notes/deployment.md)
