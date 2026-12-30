# Application boundaries

Follow [backend rules](../src/backend/BACKEND.md) and the [HTTP contract](contracts.md).

| Layer | Responsibility |
| --- | --- |
| HTTP and routers | Read cookies and headers, validate request shape, call a public use case and serialize its result. |
| Use cases | Coordinate module operations, read-only queries, transactions and outputs. |
| Modules | Own domain rules, value objects and interfaces for their repositories and adapters. |
| Queries | Build read models from explicitly allowed schemas in the current transaction. |
| Infrastructure | Supply shared clients and implement integration interfaces. Keep SQL and ORM writes in the owning repository. |

A module must never use another module's repository. Call its public interface from the use case.

## HTTP entry points

The app mounts [the v1 router](../src/backend/app/routers/v1/router.py) at
`/api/v1`. Group files by URL prefix. For example, `auth/login.py` declares
`/login` and calls the sign-in workflow. The directory endpoints under
`/auth/admin` use directory permissions. The separate `/admin` group owns
administrator status and demo endpoints. Python filenames use underscores for
hyphenated URL segments such as `api-keys`.

Keep top-level functions in `routers/v1/` limited to public endpoints. Share URL
construction in [routers/common/urls.py](../src/backend/app/routers/common/urls.py).
Use cases retain their `BaseOutput` contracts. JSON handlers declare and return
the concrete response model. The shared `ResponseModel` reads attributes and
mappings. Validate the output or its nested payload with `model_validate`.
The CSRF response reads `token` through a validation alias and publishes
`csrf_token`. Login and refresh retain the `RefreshSession` protocol so the cookie
decorator can read session data before FastAPI filters the response.
The [verification code response](../src/backend/app/routers/common/responses.py)
exposes only `expires_in` and `retry_after` and keeps mail recipient details private.
HTTP dependencies own common cache headers. Response decorators issue or expire
refresh cookies on successful operations.

The router owns its Pydantic form, response schema and public error examples.
Use cases do not declare HTTP errors. OpenAPI derives authentication errors from the
FastAPI dependency tree, including nested admin and directory checks.
The HTTP layer adds INTERNAL_ERROR to every operation and preserves client-specific
failure codes that have their own messages. It imports the operation and its Input from the same use case file.

```python
@router.patch("/me", response_model=UserResponse,
              responses=error_responses("PROFILE_UPDATE_FAILED"))
@inject
async def update_me(form: UpdateProfileForm, current_user: CurrentUser, *,
                    operation: UpdateProfile) -> UserResponse:
    changes = form.model_dump(exclude_unset=True)
    output = await operation.execute(UpdateProfileInput(current_user.id, changes))
    return UserResponse.model_validate(output)
```

`@inject` hides the operation parameter from FastAPI. A photo upload or deletion
uses GetProfile for the follow-up read. Neither path performs a profile update.

## Registration example

```mermaid
flowchart LR
    HTTP --> Router --> Signup
    Signup --> User --> UserRepo
    Signup --> Identity --> IdentityRepo
    Signup --> Credential
    Signup --> Inbox
```

1. [Registration](../src/backend/app/routers/v1/auth/signup.py) defines the HTTP request.
   Pydantic checks field constraints. `EmailInput` creates the shared immutable `Email`.
   Validation failures return 422 without the submitted input or exception context.
2. [Signup](../src/backend/app/usecases/registration/register_user.py) accepts typed input,
   coordinates modules and returns an output independent of the HTTP response model.
   User owns nickname rules and Credential owns password rules. The user and identity
   repositories unwrap the same Email for SQL.
3. For atomic writes, decorate the use case method with `@transactional`.
   The [executor](../src/backend/app/infrastructure/transaction.py) opens the session
   for the transactional operation. Repositories access that session through adapters.
   The signup workflow runs verification and mail follow-up after commit.

## Read-only queries

Use a query repository when a list or report needs a projection across module
boundaries. Keep simple reads and checks that authorize a change in the owning
module. A use case can still compose independent results from public interfaces.

```mermaid
flowchart LR
    Router --> ListUsers --> Query
    Query --> Users
    Query --> Identities
```

[ListUsers](../src/backend/app/usecases/user_directory/list_users.py) receives the
[query protocol](../src/backend/app/queries/user/directory/interface.py) by constructor
injection. The HTTP dependency authorizes administrators and managers. The use
case trims the search string and runs the query inside its existing transaction.
The [SQL adapter](../src/backend/app/queries/user/directory/infrastructure/repository.py)
returns a [typed page](../src/backend/app/queries/user/directory/model.py).

One aggregate statement computes the filtered total and global role statistics.
A second statement pages users by descending ID before a left join to identities.
Only user fields currently affect membership and order. If a future filter or sort
depends on identities, apply it to a one-row-per-user projection before paging
and apply the same filters to the count. Never sort only a returned page.
The adapter collects sorted provider names and the latest login for each user.
Users without identities have an empty list and a null timestamp. The public
demo continues to mask, cache and search its own projections separately.

For another query, add an empty package under `app/queries/<group>/<purpose>/`
with `interface.py`, `model.py` and `infrastructure/repository.py`. Inherit the
protocol directly for discovery. Declare the required schema classes in
`QUERY_SCHEMAS` in the [checker](../scripts/check_backend_architecture.py).
Review column exposure, authorization, duplicate joins, empty pages and read-only
behavior. See the [backend rules](../src/backend/BACKEND.md#read-only-query-boundary).

## Transaction scope

[The decorator](../src/backend/app/injection.py) wraps the asynchronous `execute` method.
Callers use `await operation.execute(data)`. The decorator calls `before_execute`
once before opening a session. Access checks can fail here without database work.
A returned output skips the transaction and `after_commit`, as in a disabled resend.
Undecorated operations handle their access checks directly.

```python
@transactional
async def execute(self, data: Input) -> Output:
    return await self._create(data)

async def after_commit(self, data: Input, result: Output) -> None:
    await self._notify(result)
```

The decorator resolves the [Transactions contract](../src/backend/app/common/transaction.py).
It awaits the original method inside the scope, then awaits `after_commit(data, result)`
once after the scope exits successfully. A failure in either the method or the commit
skips the hook. An exception from the hook propagates to the caller after commit.
Use `@transactional(integrity_error=InvalidRegistration)` when an operation needs a
specific domain error for a database constraint failure. Keep SQLAlchemy in infrastructure.

- `CurrentSession` retrieves the active session from a context variable. Repositories using
  it participate in a single commit. An exception escaping the operation rolls back
  the transaction. The executor resets the context before calling `after_commit`.
- `OpenSession` creates an independent session. Billing checkout reservations, profile
  photo writes and notification delivery updates can commit separately. Do not assume
  those commits will roll back with an enclosing workflow.
- Mail, Redis and payment providers do not participate in the SQL transaction.
  A failed post-commit action cannot undo committed data. Design retries accordingly.
  Each decorated call opens its own transaction. To share one commit, coordinate module calls inside a single decorated method.
- Password change and deletion codes, password resets and verification resends
  carry only the account ID, email and name in an immutable
  [MailRecipient](../src/backend/app/modules/user/account/interface.py).
  The reset and resend hooks skip token issuance and delivery when the recipient
  is absent. The HTTP acknowledgement stays the same in either case.

## Finding an implementation

Start at `src/backend/app/modules/`. Groups organize navigation only. A module cannot
import another module, even its public interface or a sibling in the same group.
Use cases call each required interface directly. Group-local `common/` holds shared
types and technical dependencies, never workflow coordination or imports from leaves.

| Folder | Responsibilities |
| --- | --- |
| `auth/` | `credential` passwords, `identity` sign-in identities, `session` sessions, `authorization` access rules, `login_attempt` throttling, `verification` codes, `oauth` provider flows |
| `user/` | `account` lifecycle, bootstrap and locking, `profile` personal settings, `directory` contacts, roles and audit, `profile_photo` photo storage |
| `billing/` | `account` payment methods and billing details, `catalog` prices, `operations` configuration, startup validation and connection checks, `checkout` reservations and status, `subscription` plan changes and reconciliation, `invoice` invoices, `portal` hosted sessions, `webhook` verified events |
| `notification/` | `inbox` in-app messages, `outbox` durable notices and recovery, `mail` queue requests, worker delivery, retries and failure archival |
| `admin/` | `status` system observations and reports, `demo` public projections, aliases and caching |
| `api_key/`, `inquiry/` | Standalone modules for developer keys and support |

Read the leaf's `interface.py` for operations and outputs, then the constructor in
`module.py` for dependencies. Policies live in `domain/`, database contracts in
`repository.py` and adapters in `infrastructure/`. Keep package initializers empty.
`app/injection.py` discovers implementations recursively without registration lists.
Keep variants sharing the same behavior together, such as AccountModuleImpl and AccountChangeModuleImpl.

GetCheckoutStatus requests subscription synchronization only for completed checkouts.
ReceiveWebhook requests it after resolving an active recipient, even without a notice.
Neither module depends on the subscription interface. Checkout also owns the deletion
guard for existing reservations. The shared customer store handles provider customer
identity in both directions, including webhook owner lookup. Checkout, account and
subscription own their specific queries. Billing modules implement their own protocols
directly. Shared payment operations in `billing/common/access.py` take explicit ports.
The container discovers nested infrastructure packages. Only the active provider
implements `PaymentProvider`. Its session accepts named business operations and
returns detached records. The adapter maps signed events before webhook policy
selects notices. HTTP reads the configured identifier patterns and header name
once through the billing input contract. Provider-specific payloads stay in the adapter.

Shared application, health and event contracts live in `common/application.py`,
`common/health.py` and `common/events.py`. Shared directory projections and photo
references describe values passed between modules. Request schemas and value objects
share text limits and normalization. User and Credential own the actual value objects.

After a successful commit the API key module selects and publishes its event.
On account deletion, session cleanup and verification cleanup run independently before
waking notification delivery.
Mail queues account messages and owns expiry, retry timing and failure archival.
Outbox records durable notices and wakes delivery with an empty broker payload.
Both rely on shared transport interfaces without calling each other.

## Other entry points

- `main.py` owns lifespan and health routes. `health/get_readiness.py` probes database
  and Redis. The admin status use case runs system observation and billing operations
  concurrently, then passes the results to the status module for reporting.
  Demo caches only sanitized projections and loads data lazily on a cache miss.
- HTTP authentication dependencies use `request_access/`. Login and authenticated
  requests share the [Principal output](../src/backend/app/usecases/request_access/principal.py).
- The SSE route calls `events/stream_events.py` through the authenticated account.
  The use case depends on `EventStream`. HTTP formats frames, and realtime infrastructure
  handles Redis. Module event definitions stay with the owning domain.
- Workers and CLI commands enter through application operations. They must validate
  untrusted values even when there is no HTTP request.

## Search and pagination contract

## Backend usage

Reuse `PageQuery`, `PageSizeQuery`, `SearchQuery` from `app.http.dependencies.query` in list routers and its `DEFAULT_PAGE_SIZE`:

```python
page: PageQuery = 1,
page_size: PageSizeQuery = DEFAULT_PAGE_SIZE,
search: SearchQuery = "",
```

These are scalar query parameters, not a request body. FastAPI rejects invalid values with 422: page >= 1, page_size 1–100 (default 20), search <= 200 characters. Length validation happens before trimming, preserving the existing contract. Use cases or modules trim leading/trailing whitespace; an empty search adds no search predicate. Do not silently truncate.

Extend `PageResponse[DomainItemResponse]` for a named domain response; add summary metadata where needed. It supplies `items`, `total`, `page`, `page_size` while preserving the existing admin schema name and flat JSON. Reuse generated frontend types; do not introduce handwritten copies.

Repositories own searchable fields and sorting. For literal substring matching, use `icontains(search, autoescape=True)` as in `SqlUserDirectoryQueryRepository.list_users` so `%` and `_` are literal, not caller-provided wildcards. Case matching follows the database/collation; do not promise universal Unicode equivalence. Count and rows must use the same authorization/filter predicates. Use deterministic ordering with a unique tie-breaker (admin: descending ID), then offset `(page - 1) * page_size` and limit. Do not load all rows to count or paginate. The count and page are a read-time view, not a transactionally frozen snapshot across requests.

An out-of-range page returns empty `items`, the actual filtered `total` and the requested `page`. The UI may clamp/refetch after success. Empty results are 200, not 404. Keep authorization before list access. Domain summaries may be global; label them separately from filtered total.

Growing collections require server pagination. Cursor pagination needs its own explicit contract and is not provided by these offset helpers. Existing API keys return the complete collection with no count cap; this compatibility exception remains until a separate API migration coordinates provider, pinned consumer contract and generated types.

## Frontend usage

See the pinned [collection guide](../src/frontend/notes/collections.md) and [Korean guide](../src/frontend/notes/ko/collections.md) for `useCollectionQuery`, `useClientPagination`, `getPagination` and wiring examples. Remote queries default to submitted search; local catalogues may search immediately. Applied search/filter/page-size changes return to page 1. Unknown totals must not clamp an in-flight request. Request cancellation, stale-account protection and desktop/realtime recovery remain in domain hooks.

## Verification

Run root `make check` and `make test`. `make contract-check` confirms this extraction does not change the published or pinned OpenAPI schema. Admin integration tests cover defaults, limits, literal search, trimming, authorization and empty/out-of-range results. Frontend tests cover query transitions, local shrinking/reset and existing request/render isolation.
