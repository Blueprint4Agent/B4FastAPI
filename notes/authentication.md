# Authentication and account security

## Runtime modes and roles

`APP_MODE=development|production` controls product behavior, independently of the
`APP_ENV` telemetry label and Vite's build mode. The default remains development
for local compatibility. The Docker example explicitly selects production.
Production requires `LOGIN_ENABLED=true`; unknown modes or login-free production
fail configuration/startup validation. Set the mode explicitly for deployments
and deploy the coordinated backend `/config` contract and B4React together.

Both modes open the template home (`/home`) by default, including for guests. Account
actions still require authentication. Development exposes GitHub, User guide and a
separate component showcase menu. Production
omits these links, redirects direct showcase/preview URLs to the template home (`/home`), and never renders a showcase behind authentication dialogs. Normal user
API-key management remains a product feature. Runtime gating does not remove
showcase JavaScript from the shared build. The separate Style Studio remains an
explicitly enabled loopback-only development tool, not a production API.

Login-free development uses only a dedicated active bootstrap identity without a
password. A matching normal-account email or a bootstrap identity whose role was
changed fails startup; no existing account is promoted automatically. Production
never provisions bootstrap identities and rejects their bearer sessions and API
keys, including tokens issued before switching modes. It does not delete their
data or silently convert them to ordinary accounts. Review linked data before
retiring old development identities; use a separate real account in production.

| Permission                                           | User | Manager | Admin |
| ---------------------------------------------------- | ---- | ------- | ----- |
| Own account, API keys and billing                    | Yes  | Yes     | Yes   |
| Read user directory and role statistics              | No   | Yes     | Yes   |
| Implicit access to admin-only guards                 | No   | No      | Yes   |
| Change another user's role/profile/billing over HTTP | No   | No      | No    |

Roles are explicit allowlists, not an automatic inheritance hierarchy. Managers
can read names, email addresses and the existing directory metadata, but cannot
edit other accounts. Future administrator endpoints must opt in explicitly.

Provision the first administrator from a normally registered/OAuth account:

```sh
make user-role EMAIL=operator@example.com ROLE=admin
make user-role EMAIL=manager@example.com ROLE=manager
make user-role EMAIL=manager@example.com ROLE=user
```

The CLI requires login enabled and access to the intended backend environment.
The standalone command registers its related ORM models independently of server startup.
No role-change HTTP API is introduced. Current DB roles authorize subsequent
requests without reissuing tokens; reload account data to refresh navigation.
The last active administrator cannot be deleted or demoted to either user or
manager. Role changes and their audit rows commit atomically. No-op assignments
create no audit entry. `role_change_audit` stores target numeric ID, old/new roles,
UTC time and the CLI OS username (`cli:...`), not a verified application actor.
This is a trusted-operator record, not tamper-proof auditing. It contains no email
or credentials and is retained after account deletion; operators control access
and retention through DB operations, not an exposed management endpoint.

Apply migration `0010_role_change_audit` before deploying. The existing role
column is VARCHAR(20), so existing values need no conversion on upgrade. Before
rolling back to a two-role release, export required audit records and downgrade:
the migration demotes managers to users and drops the audit table. It preserves
existing administrators and users. Back up and review the target database first.

Environment examples use section dividers and a `Values` comment directly above each managed variable. `make env-sync docker-env-sync` synchronizes layout/comments with backups while preserving existing values and extra keys. Local `.env` files and backups are not committed.

## Administrator server status

Only administrators may read server status. Keep secrets, connection strings and raw
provider failures out of the response. Check the [API contract](../contracts/README.md)
for the public payload.

## Disabled feature boundaries

Public `/config` exposes one effective `billing_enabled` flag from `STRIPE_ENABLED`.
`STRIPE_ENABLED=false` removes billing shortcuts, settings navigation/content, plan routes
and profile tier/upgrade UI. Billing hooks remain idle until configuration explicitly
allows the feature, including focus/online/desktop recovery. Direct disabled URLs fall
back to Home (plans) or General settings (billing). There is no separate subscription switch: payment methods, billing profiles, invoices and
plans are enabled or disabled together. Enabling Stripe requires valid subscription prices.
The obsolete subscription environment variable is ignored and should be removed from deployments.
Turning Stripe off does not cancel existing provider subscriptions.

Enabled Stripe performs a read-only API authentication check during FastAPI lifespan.
Authentication rejection, permission errors, invalid configuration and connection failures
abort startup before migrations/serving. Disabled Stripe performs no provider request.

Login-disabled mode rejects signup, refresh and email/OAuth entry mutations before I/O.
Email-disabled mode rejects direct email verification without consuming the token; password
reset and account deletion retain their existing guards. Verification resend remains an
account-neutral no-op when email is disabled. Email-only routes and OAuth entry UI are
hidden according to public config. OAuth callbacks check the current feature/provider
configuration before consuming state or exchanging a code. Password login/signup continue
working with email and OAuth disabled; new email accounts are already verified in that mode.
Feature settings are process configuration, so changing environment values requires restart.

## Mail recovery access

No application role (user, manager or admin) grants cross-account lifecycle-mail HTTP access. The metadata-only inspection/retry CLI requires trusted deployment-operator shell/DB access, like the role CLI. See [mail operations](infrastructure.md#event-policy).

## Production signing key

Production rejects blank/example keys, surrounding whitespace and keys shorter than
32/48/64 UTF-8 bytes for HS256/HS384/HS512. Generate a unique random value with
`python3 -c "import secrets; print(secrets.token_urlsafe(48))"` and set `SECRET_KEY`
in the deployment environment before startup. Length validation cannot prove entropy.
Development retains its existing behavior. `make project-init` replaces the published
example placeholders but preserves existing configured keys.

Do not automatically rotate an existing deployment: changing the key invalidates
JWTs and key-derived API credentials/verification data, and can affect encrypted
mail recovery data. Plan rotation separately.

Admins see the real admin menu without the redundant demo entry. Home includes profile, inbox, support and realtime capabilities and signed-in shortcuts. The public inquiry demo at /demo/admin/inquiries uses synthetic localized records only, with no inquiry HTTP requests or mutations; DEMO_ENABLED still controls access.

## Cookie refresh CSRF protection

Browser refresh uses a synchronizer token tied to the Redis refresh session:

1. Request `GET /api/v1/auth/csrf` with credentials and `X-CSRF-Bootstrap: 1`.
2. Send the returned `csrf_token` as `X-CSRF-Token` on `POST /api/v1/auth/refresh`.
3. Missing, invalid or another session's proof returns `403 CSRF_INVALID` before renewal.

Both successful responses use `Cache-Control: no-store`. Never log or persist the proof.
The frontend keeps it request-local and bootstraps on every refresh, including reload,
OAuth return and desktop/session recovery. This adds one request per refresh, with no
retry loop or second session store. A failed bootstrap stops refresh.

The bootstrap validates both HttpOnly refresh cookies and requires a custom header,
forcing cross-origin browsers through CORS preflight. Configure `CORS_ORIGINS` with
only trusted frontend origins; do not allow arbitrary origins or untrusted subdomains.
HTTPS cookies still use `Secure; HttpOnly; SameSite=None` for separate-site deployments.
This policy relies on the browser's same-origin/CORS enforcement for token disclosure.
HttpOnly does not itself prevent CSRF, and CSRF tokens do not protect against XSS.

CSRF state is a random 256-bit secret under `refresh_csrf:<session_id>`. Concurrent
bootstrap calls reuse one value via Redis SET NX. Existing sessions initialize lazily
without extending their TTL. Refresh extends the proof TTL alongside the session;
logout/account revocation removes both. No SQL migration or forced logout is required.

Only complete explicit JSON `refresh_token` and `session_id` credentials bypass the
CSRF check. Partial input that falls back to either cookie still requires a proof.
Bearer/API-key authenticated routes retain their existing authentication. This change
does not add login-CSRF protection to password login or change OAuth state binding.

Roll out the matching frontend and backend together. Older browser clients without
this handshake will receive 403 on refresh. Keep backend Origin validation and login
CSRF review as separate follow-ups; they are not claimed as implemented here.

## Personal profile and account security

Issue #92 separates the standalone `/profile` page from Account settings.
The sidebar profile dropdown and Account Go to profile action open it inside the
existing AppShell, preserving sidebar width and expansion. It is private to the signed-in account; there is no public
profile URL or arbitrary-user profile lookup.

Profile owns name, managed photo, optional Bio (100 characters), optional country/region and read-only signup date. Country and city/region are chosen from linked dropdowns, never geolocation. Account owns current name (inline editing), email, connected sign-in providers, signup date, password
change and deletion. Its profile action opens the standalone profile page.

The `name` field is a non-unique nickname. Signup and edits require 2–50 Unicode code points after NFC normalization, trimming and collapsing spaces. Letters with combining marks, decimal digits, spaces and `_ - . '` are allowed. Include at least one letter or digit. Emoji, line breaks and controls are rejected. New OAuth accounts with an invalid provider name get `User-` followed by eight random hexadecimal digits. Returning logins preserve the saved name.

GET/PATCH `/api/v1/auth/me` remains the source of truth. Bio is trimmed; blank/null clears it and omission preserves it. Location is a
validated country:region catalog ID; null clears it and omission preserves it. Signup date, role and credential
availability cannot be edited. `has_password` only indicates whether an existing
email credential can be changed. No credential hashes or storage keys are exposed.
Apply migration `0016_personal_profile` with `make db-migrate` before rollout.
The managed photo endpoints and storage policy are unchanged.

## Password change

A bearer session requests POST `/api/v1/auth/me/password/code`. The service sends a
six-digit code only to that account's registered email through the existing Celery
mail task (`password_change`). POST `/api/v1/auth/me/password` accepts `{code, password}`.
Signup, login, change and reset use the same password strength policy. OAuth-only accounts
manage passwords with their provider; this endpoint never creates email credentials.
API keys alone cannot authorize either operation.

The shared account-deletion challenge implementation retains separate Redis keys
and HMAC domains for each purpose. Codes expire after ten minutes, are single-use,
and only the latest issued code is valid. Issuance is limited to once per 30 seconds and
five times per hour. Five incorrect attempts lock verification/issuance for the
remaining ten-minute attempt window; resend does not reset it. Concurrent consumers
cannot both succeed. Cache/queue failures fail closed. A consumed code must be
reissued after a database failure. Credential replacement uses compare-and-swap.

Refresh sessions are revoked before the credential commit. Existing access tokens
remain valid until their normal expiry; API keys are unchanged. The current browser
also signs in again on its next required refresh. Revocation and DB replacement are
not a distributed transaction: a failure may revoke sessions without changing the
password. The UI reports failure and requires another code rather than claiming success.

`EMAIL_ENABLED=false` rejects code issuance, password changes, forgot/reset password,
and deletion, including previously issued proofs. UI explains the restriction and
disables the affected actions; it never bypasses email proof. Profile edits and normal
login remain available. Mail queue acceptance is not proof of SMTP delivery. Restart
API/workers with matching versions when adding the new mail kind.

## API authentication policy audit

This inventory describes this repository's current policy, not an industry requirement.
An application API key (`X-API-Key`) and the backend's Stripe key are different credentials.
Stripe keys belong only in backend configuration and do not authenticate callers to this API.

| Operation (under `/api/v1`)                             | App API key    | Additional requirement                                             |
| ------------------------------------------------------- | -------------- | ------------------------------------------------------------------ |
| `GET /billing/config`                                   | Accepted       | Active owner                                                       |
| `POST /billing/setup-sessions`                          | Accepted       | Active owner                                                       |
| `GET /billing/setup-sessions/{session_id}`              | Accepted       | Owned Stripe session                                               |
| `GET /billing/payment-methods`                          | Accepted       | Only own methods                                                   |
| `POST /auth/me/password/code`, `POST /auth/me/password` | Rejected (401) | Bearer session, enabled login/email, purpose-bound code and limits |
| `POST /auth/me/deletion-code`                           | Rejected (401) | Bearer session, enabled login/email, issuance limits               |
| `DELETE /auth/me`                                       | Rejected (401) | Bearer, matching email, one-time code, last-admin protection       |
| `GET /auth/admin/users`                                 | Accepted       | Key owner must currently have admin or manager role; otherwise 403 |
| `GET /auth/admin/user-role-stats`                       | Accepted       | Key owner must currently have admin or manager role; otherwise 403 |
| `GET/PATCH /auth/me`                                    | Accepted       | Active owner                                                       |
| API-key create/list/delete/status                       | Accepted       | Only own keys                                                      |
| `GET /events/stream`                                    | Accepted       | Only own event channel                                             |
| `POST /auth/logout`                                     | Accepted       | Clears owner's refresh sessions; access JWTs expire normally       |

Exactly six operations are bearer-only; the two read-only directory operations accept keys and independently
check the owner's current database role. Keys do not have billing or other endpoint scopes.
They currently also allow profile edits, management of the owner's other keys and logout.
Billing now accepts that same owner authority; account deletion remains bearer-only.

When both bearer and API key are supplied to an operation accepting either, both must be
valid and identify the same user. An expired/invalid bearer can cause 401 even with a valid
API key; conflicting users cause 403. Bearer-only operations do not inspect X-API-Key.

`POST /auth/refresh` is a separate refresh-token/session exchange. API-key or access-token
authentication alone is insufficient; it uses JSON or refresh cookies. Signup/login, email
verification/reset and OAuth have their own password, one-time-token, state or feature checks.
The absence of an OpenAPI security lock does not mean those checks are absent.

Swagger uses OAuth2PasswordBearer for sessions: Authorize with the application's email as
username and account password to call `/auth/token`. APIKeyHeader uses the app key value
as X-API-Key. Locks indicate an authentication scheme, not a successful permission check.
An APIKeyHeader authorization does not authorize the separate bearer-only scheme.
Swagger security declarations match the audited guards; business role/feature checks can
still reject authenticated calls. The shared INVALID_TOKEN message currently says
"Invalid refresh token" even when a bearer-only guard rejects an API-key-only request;
use the credential scheme and error code to diagnose that case.

Evidence: `app/http/dependencies/authentication.py`, the auth/billing/API-key/events routers, runtime OpenAPI, and
`tests/integration/api/v1/auth/test_api_auth_policy.py`. Tests issue real application keys
in an isolated SQLite database, check both bearer-only operations and all twelve billing key guards, test both admin role
outcomes, exercise accepted operations and verify the exact OpenAPI exception inventory.
No production user or real account is changed by these tests. Billing key access is covered by the real-key registration and ownership integration tests.

Production mode rejects development bootstrap identities for both bearer and API-key authentication. See [runtime modes and RBAC](#runtime-modes-and-roles).

Bearer-only code checks: POST /auth/me/password/code/verify and POST /auth/me/deletion-code/verify. These check the active code without consuming it or extending its expiry; the final action revalidates and consumes it.

`GET /events/stream` returns `Cache-Control: no-store` for authenticated per-user SSE payloads.
The stream remains `text/event-stream`, proxy buffering remains disabled, and authentication,
event framing and reconnect/replay behavior are unchanged. The events API contract test owns this header assertion.
