# B4 API contract baseline

This guide records the existing HTTP contract for a shared React frontend and
alternative backend implementations. `src/contracts/openapi.json` is the versioned baseline;
this document covers behavior that TypeScript generation cannot express.

## Ownership and regeneration

FastAPI route and model declarations define one contract. Swagger UI and ReDoc
read `/openapi.json`. The exporter uses the same schema, including named error
examples. Each operation lists its declared failures and credential errors.
Changing examples on an existing operation requires a coordinated client update.

The billing webhook consumes the original signed JSON bytes and the configured
provider signature header. It does not deserialize a client request model.
CSRF bootstrap requires both HttpOnly refresh cookies and `X-CSRF-Bootstrap: 1`.
Validation errors identify the submitted field (`username` for the OAuth token
form and `email` for JSON login).

Do not edit `src/contracts/openapi.json` or `src/frontend/src/api/generated/openapi.ts` manually.
The export uses OpenAPI 3.1 and the current API version `0.1.0`; it does not start
the lifespan, run migrations, or connect to DB/Redis. The exported title is fixed
to `B4 API` so deployment branding does not alter the baseline.

From the repository root, `make contract-export` updates the provider snapshot.
When a frontend consumer adopts new endpoints, update its snapshot in a B4React PR
with provenance/generated types/callers, then pin the merged child. A provider may
add paths, methods and new components without changing the pinned consumer snapshot
when every existing operation, component and global setting remains identical. See [update order](development.md).
`make frontend-api-generate` uses only the child's own snapshot.

Run `make verify-plan` / `make verify` before committing. `contract-check` validates
export freshness and strict additive compatibility with the pinned child snapshot. `frontend-api-check`
detects generated TypeScript drift. These gates do not prove cross-backend runtime compatibility.

Changes to paths, methods, field names, required/null behavior, status codes,
security requirements, or event payloads must be reviewed with both consumers and
providers. Preserve current operation IDs/component names when possible. An
added error enum can require updates to exhaustive frontend message maps even
when the HTTP change otherwise appears additive. Future Spring Boot support must
pass the same behavioral scenarios; publishing this file alone is insufficient.

## HTTP and errors

- Domain APIs use `/api/v1`; `/config`, `/health/live`, and `/health/ready` are also
  public frontend-facing contracts. API JSON field names use the published spelling,
  including `snake_case`. Dates/times use the schemas' `date-time` strings. Preserve
  each field's optional/null distinction and integer representation.
- Protected routes accept Bearer JWT or `X-API-Key`. If both are supplied, a bad
  Bearer token is not ignored; valid identities must belong to the same user.
  API-key authentication checks expiry/revocation and records usage.
- Domain errors use `{ "detail": { "error": "CODE", "message": "...", "details": {} } }`;
  `details` may be absent/null. A status shared by Auth and API Key errors is an
  `anyOf` of their response models, not an overwritten response declaration.
- JSON requests reject unknown fields. A profile PATCH requires at least one field.
  Omit an unchanged name. An explicit null name and legacy photo keys are invalid.
  Clearing a nullable field still requires sending null. Refresh accepts a missing body.
- Authentication acknowledgements use `MessageResponse` and code requests use
  `VerificationCodeResponse`. The webhook returns `BillingWebhookResponse`.
- Photo GET query validation returns an array in `detail`. PUT image validation
  returns an auth error object. DELETE does not declare upload validation errors.
- Request validation uses HTTP 422 and FastAPI's `HTTPValidationError` shape.
- Unexpected errors before a response starts use HTTP 500 with
  `{ "error": "INTERNAL_ERROR", "message": "An unexpected error occurred." }`.
  Domain 500 responses retain their `detail` envelope. This baseline deliberately
  describes both existing shapes. Framework routing failures such as unknown
  paths/methods are outside the domain-error contract.
- Request correlation headers are `X-Request-ID` and `X-Trace-ID`.
  FastAPI uses the valid active OpenTelemetry trace ID for `X-Trace-ID` and logs;
  an inbound `X-Trace-ID` cannot override it. Without an active span, the existing
  traceparent / X-Trace-ID / generated-ID fallback applies. A correlation ID alone
  does not guarantee an exported trace (for example unsampled requests).

## Authentication, cookies, and OAuth

- `POST /auth/login` (under `/api/v1`) accepts JSON, returns access/refresh tokens
  and the user, and sets two separate cookies: `template_refresh_token` and
  `template_refresh_sid`. The SID is supplied through a cookie, not the JSON response.
- Both cookies use `HttpOnly`, `Path=/`, and no explicit Domain. HTTPS uses Secure
  and SameSite=None; HTTP uses SameSite=Lax. HTTPS detection honors the first
  `X-Forwarded-Proto` value, so the deployment proxy must control that header.
- `remember_me=true` adds persistent expiry; false creates browser-session cookies.
  Server refresh-session TTL is `REFRESH_TOKEN_EXPIRE_DAYS` in both cases.
- `POST /auth/refresh` accepts optional JSON `refresh_token`, `session_id`, `user_id`.
  Non-empty token/SID fields take precedence over cookies. A missing user ID is
  resolved from the stored SID. Browser clients must first GET `/auth/csrf` with
  credentials and `X-CSRF-Bootstrap: 1`, then send `{}` with `X-CSRF-Token`.
  Cookie fallback requires a session-bound proof; fully explicit token/SID input
  remains supported. Bootstrap and successful refresh responses are `no-store`.
  See [CSRF protection](authentication.md) for lifecycle and rollout requirements.
- Successful refresh issues an access token, retains the existing refresh token
  and SID, extends server TTL, and reissues cookies according to the stored
  remember-me setting. This is **not refresh-token rotation**.
- Logout invalidates **all refresh sessions for that user** and expires both
  cookies. Previously issued JWT access tokens are not revoked by logout.
- `/auth/token` accepts OAuth2 form data for token tooling. It returns tokens but
  does not set browser refresh cookies; use `/auth/login` for browser login.
- OAuth start returns 307 plus Location to the provider. Callback success returns
  307 to `APP_BASE_URL` + success path and sets persistent refresh cookies.
  Provider/domain failures redirect to the failure path with `error` and, for
  domain failures, `message` query parameters. Invalid provider enum/query input
  can still produce 422 before the handler; unexpected errors can produce 500.
- CORS must allow the actual web/Tauri origin with credentials. Proxy-generated
  callback URLs must preserve the public scheme/host.

## Configuration and readiness

- `/config` exposes login/email/OAuth flags and provider names. When login is
  disabled, startup may supply a bootstrap user/access token. Clients must not
  treat a failed config fetch as `login_enabled=false`.
- `/health/live`: 200 `{ "status": "ok" }`.
- `/health/ready`: 200 when `status=ok`, 503 when `status=degraded`; `checks`
  includes database/redis results (`ok` or `failed` in the current implementation).
  A replacement backend must provide the public readiness adapter used by Tauri.

## SSE event contract

- `GET /api/v1/events/stream` returns `text/event-stream`, never a JSON document.
  The frontend uses fetch streaming with Authorization and credentials.
- Each frame uses `id`, `event`, and a JSON `data` field; the connected frame
  additionally supplies `retry` in milliseconds. Heartbeats use `ping`.
- JSON data contains `id`, `type`, `version` (currently `v1`), `ts`, and `payload`.
  The OpenAPI media-type extension `x-sse-event-schema` points to
  `RealtimeStreamEvent`; the HTTP body itself remains a string stream.
- `connected`: payload `{ user_id, channel }`. Treat channel as an opaque value.
- `ping`: currently an empty payload.
- `api_key.created`, `api_key.status_updated`, `api_key.deleted`: payload
  `{ api_key: APIKeyResponse }`. Raw API-key secrets are never event payloads.
- `RealtimeEvent` describes the generic envelope, while `RealtimeStreamEvent`
  and `APIKeyEvent` describe known event types. Frontend types are generated from
  these schemas. Unknown event types can be ignored for forward compatibility.
- Delivery uses live pub/sub, not a durable log. Last-Event-ID is accepted for
  diagnostics only; there is no replay or exactly-once guarantee. Once a stream
  starts, failures close it rather than returning a JSON error/status change.

## Known follow-up work (not guarantees of this baseline)

- Browser SSE reconnect currently does not guarantee a fresh REST snapshot;
  disconnected clients can miss changes. Add resource revalidation on reconnect
  before claiming loss recovery. Desktop session recovery alone is insufficient.
- On failed refresh, the router attempts cookie deletion on its injected response,
  but the global exception handler creates another response. Cookie deletion is
  not currently guaranteed on this failure path.
- Generated TypeScript is not runtime payload validation. The existing API-key
  event consumer only partially checks incoming records.
- Spring Boot provider tests, database migration portability, and live stack switching are later work.

## Admin user directory

`GET /api/v1/auth/admin/users` requires the current database role `admin`, including
for bootstrap identities. Supports `page` (1+), `page_size` (1–100, default 20),
`search` (literal name/email substring, max 200), `role` and `is_active` filters.
Returns newest user IDs first with filtered total and global account counts.
Each user has identity, role, active/verified flags, signup time, login providers
and the latest successful login across linked identities (nullable if never recorded).
Active means account enabled, not currently online. IPs, user agents, passwords,
tokens and provider identifiers are excluded. This read-only snapshot is not a full
login audit/history or live-presence feed. No role changes are exposed through this API.

Account deletion: `DELETE /api/v1/auth/me` accepts `{email, code}` with bearer authentication
(API-key-only requests are rejected), returns 204 and expires both refresh cookies.
Deletion removes owned credentials/identities/API keys and rejects subsequent use of
all previous tokens. Matching email and last-admin protection have typed error codes.
Verification accepts the existing language headers for the queued welcome message.

`POST /api/v1/auth/me/deletion-code` sends only to the session owner, returns expires_in=600/retry_after=60, and documents typed 429/503 responses. A six-digit code is required even for OAuth accounts; disabling email fails closed.

## Billing setup

`/api/v1/billing` provides bearer-or-application-API-key config, setup-session creation/status and
customer-scoped card/Link cursor lists. No charges or local payment status are created.
See [billing setup](billing.md) for exact retry and ownership semantics.

Subscription billing exposes authenticated plans, current subscription, checkout creation and owner-checked return status. Monetary amounts use minor currency units; clients send only plan/currency/request UUID, never price/customer/amount/URLs. Only paid=true confirms payment; current subscription is read from Stripe. Account deletion can return ACCOUNT_BILLING_REVIEW_REQUIRED for checkout history pending operator reconciliation.

Subscription management adds owner-scoped POST /billing/subscription/change with expected_version and period-end-only free/monthly/annual/keep semantics. Subscription snapshots expose can_manage/change_version/pending_plan/pending_effective_at. Billing profile, four recent invoices and restricted portal sessions are authenticated; customer/URLs/prices remain server-owned.

Profile photos use authenticated binary PUT/GET/DELETE `/api/v1/auth/me/photo`.
PUT accepts at most 8 MiB of actual PNG/JPEG/WebP/GIF pixels and returns UserResponse;
GET returns private no-store WebP for the current owner/revision; DELETE clears it.
New account JSON stores an API reference, not Base64. Existing external/data URLs are
still readable. PATCH photo inputs (including null) now return 422; adopt the new
endpoints together with the client. New failures include 413 size, 422 image validation,
409 concurrent change, 404 missing photo and 503 storage unavailable. Failed upload
must not replace confirmed client state; binary reads need bearer/API-key headers.

Domain error descriptions for HTTP 413 and 422 use the pinned phrases `Content Too Large` and `Unprocessable Content`. Python standard-library wording differs between 3.12 and 3.13; these differences must not change the shared OpenAPI baseline.

## Runtime layout

`GET /config` includes optional `app_layout: sidebar | topnav | focused` with a `sidebar` default. The provider reads APP_LAYOUT at process start and returns it with Cache-Control: no-store. Older providers may omit it; clients use their source fallback. Production ignores browser layout previews. No new endpoint, account preference or data migration is involved.
