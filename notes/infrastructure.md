# Infrastructure and delivery

## Celery background execution

Celery 5.6 uses real Redis, independent of the API's `REDIS_IN_MEMORY` option.
Signup verification and password-reset emails now execute in Celery.
Email-enabled installations require a standalone worker; the API readiness endpoint
does not imply Celery readiness. Run a single Beat scheduler for lifecycle delivery and billing reconciliation.

## Run locally

Run `make backend-install` and `make env-sync`. Start a real Redis instance.
Set `CELERY_BROKER_URL` in `src/backend/.env` if it differs from the API Redis;
an empty URL uses the existing encoded Redis host/port/database/password settings.
Use `rediss://` for a TLS broker. Do not put broker secrets in shell arguments.

In separate terminals:

```sh
make celery-worker
make celery-beat
make celery-ping
make celery-probe
```

The probe command prints a publication ID, not an execution receipt. Look for
`Celery probe completed` with that task ID in worker logs. Beat scans the lifecycle mail outbox every minute. Run exactly one
Beat per deployment. Local `solo` pool supports macOS development; use prefork on
Linux production (`CELERY_POOL=prefork CELERY_CONCURRENCY=2 make celery-worker`).
Solo cannot enforce process-based time limits and is not the production default.
Set `CELERY_BEAT_SCHEDULE` to a deployment-specific writable path for local Beat;
the default is `/tmp/b4fastapi-celerybeat`.

## Docker

Build the current application image with `make docker-build`, synchronize examples
with `make docker-env-sync`, and configure real Redis in `docker/.env`.
For the bundled broker, run `cd docker && docker compose up -d redis` first.
For an external broker, configure its URL instead. Then run from the repo root:

```sh
make docker-celery-up
# stop worker and Beat, preserving API and Redis
make docker-celery-down
```

The optional `celery` profile uses the same backend image with separate commands.
Worker uses prefork with two processes; Beat persists its schedule in a volume.
These explicit targets do not implicitly start/replace databases or brokers.
`docker-up`/`docker-deploy` now start/update and health-check the worker before the
API when both LOGIN_ENABLED and EMAIL_ENABLED are true. They also start the bundled
Redis if it is the mail broker, even when the API uses fakeredis. A worker health
failure stops the API rollout. Worker startup validates SMTP configuration and,
when SMTP_VALIDATE_ON_STARTUP=true, its connection. Beat remains opt-in: update it
with `make docker-celery-up` when changing schedules. Keep API/worker images
compatible while rolling out tasks. Do not scale Beat. In containers, do not use
localhost for another container's Redis. Worker/Beat retries broker startup;
Compose's detached start alone is not a worker readiness check. Use inspect ping
and the probe via `docker compose exec celery-worker ./.venv/bin/celery -A
app.workers.app:celery_app ...` (replace `...` with `inspect ping` or
`call b4fastapi.probe`).

## Execution contract

- JSON only, UTC, dedicated configurable queue and Redis key prefix. Give each
  independent deployment unique `CELERY_QUEUE` and `CELERY_KEY_PREFIX` values when
  sharing Redis. Namespacing is not an access-control boundary.
- Late acknowledgment, worker-loss redelivery, prefetch one, 240/300-second soft/
  hard limits and 3600-second visibility timeout. Tasks must be idempotent.
  A repeatedly crashing task can be redelivered indefinitely: monitor and quarantine
  domain failures before adding production business tasks.
- Ordinary exceptions are not automatically retried. Define bounded retries for
  known transient domain failures. Mail implements bounded delivery retries and
  a Redis failure archive as described below.
- `await publish_task(name, payload=...)` runs synchronous broker publication in a
  thread, attaches task/trace IDs and redacts argument displays. Publication errors
  propagate for service-layer normalization. A timeout can be ambiguous; a task ID
  is not a deduplication guarantee. Broker payloads still contain the actual data.
- ContextTask isolates task log correlation; it does not propagate OTel spans.
  Existing HTTP OTel exporter initialization is not run in these separate processes.
- Persist future billing schedules and idempotency records in the application DB.
  Do not enqueue month-long countdowns. Beat should dispatch short due-work scans.
  DB commit plus broker publication needs an outbox/recovery strategy where loss
  is unacceptable. Redis AOF/backup/eviction policies also affect durability.
- Never use Celery acknowledgment as proof of exactly-once payment or SMTP delivery.

## Authentication mail

The notification queue in `modules/notification/mail/infrastructure/queue.py` publishes via the shared `TaskPublisher`. `b4fastapi.mail.send` runs
`NotificationDelivery` in a standalone worker; the API no longer starts a BRPOP consumer.
EMAIL_ENABLED=false skips both publication and consumption. Existing
EMAIL_QUEUE_MAX_RETRIES (default 3) and EMAIL_QUEUE_RETRY_DELAY_SECONDS (default 2)
mean one initial SMTP attempt plus up to three delayed retries. Delays release the
worker instead of sleeping inside its processing loop. EMAIL_QUEUE_BLOCK_TIMEOUT_SECONDS
was removed; old local values can be removed during env synchronization.

Every job carries creation/expiry timestamps based on the corresponding token TTL.
Expired or malformed messages are archived without SMTP delivery. Tokens remain
validated by the API; this expiry check is an additional stale-mail guard. Reissuing
or consuming a token may invalidate a queued link earlier than its TTL.

The worker delegates terminal records to `MailFailureArchive`. The notification
adapter builds the key and JSON. The synchronous `HashWriter` supplied by
`infrastructure/redis/provider.py` targets the broker database even when the API cache runs in memory.

Terminal failures go to the Redis hash `<CELERY_KEY_PREFIX>mail:failures` in the
Celery broker, keyed by task ID. Records include original message, trace ID, reason,
attempt and failure time. Repeated writes overwrite the same entry. No raw SMTP
error text or token link is logged. The task completes after archiving, so Celery
SUCCESS means processing finished, not necessarily that SMTP delivery succeeded.

If archival fails, a 60-second retry carries failure_reason and only retries
archival, without another SMTP attempt. These storage retries are unbounded until
Redis recovers. If the replacement message itself cannot be published, or a worker
is killed before acknowledgment, the original delivery can be redelivered and may
repeat SMTP. SMTP does not provide exactly-once delivery. Monitor retry logs,
worker availability and failure archive growth; persistent process crashes also
need operator intervention.

The failure archive contains recipient data and secret links: restrict Redis
access and define operational retention/cleanup. It has no automatic expiry or
public API. Inspect its count using HLEN and retrieve individual records only in a
secure operator session. Do not blindly replay archived authentication messages;
request a fresh verification/reset link instead. Redis persistence, backups and
no-eviction policy determine archive durability. No SQL migration is required.

## Upgrade from the legacy mail queue

1. Pause new signup/resend/reset requests or put the service in maintenance mode.
2. Keep the old API/worker running until `queue:mail:jobs` is empty and in-flight
   sends/retries have completed; queue length alone is not proof of completion.
3. Securely inspect/back up `queue:mail:dlq`; it is left untouched by this release.
   Resolve failures by requesting fresh links after rollout, not by copying these
   envelopes into the Celery queue. Do not flush shared Redis.
4. Deploy the new image/config and standalone worker, then the API. Docker startup
   now waits for the worker when mail is enabled. For manual deployment use inspect
   ping and a test mailbox before reopening requests.
5. Monitor delivery and the new failure archive. If rolling back, stop new
   publications and drain Celery first; old APIs cannot consume Celery messages.

No automatic legacy import is performed. For users who have not enabled email or
have no pending messages, there is no backlog to migrate. Never run old producers
while assuming the new worker will consume their list envelopes.

Subscription-start, plan-change and account-deleted mail use migration 0011 encrypted outbox. Deletion notice commits with deletion. One Celery Beat scans every minute; existing auth/welcome mail policy remains unchanged. See [billing setup](billing.md) for webhook activation, retention, key rotation and duplicate-delivery limitations.

The current deployment supports one payment provider. Both `billing_customers`
and `billing_checkouts` use `(user_id, livemode)`. The customer table retains
`stripe_customer_id` (globally unique) and `stripe_subscription_id`. Switching
providers requires reconciling customer mappings, prices, pending checkouts,
stored snapshots and webhook routing before enabling writes. Concurrent providers
require a provider discriminator in both keys and provider-scoped uniqueness.
Changing the backend adapter alone does not replace the frontend payment SDK.

Billing reconciliation (b4fastapi.billing.reconcile) runs every 300 seconds, reads at most 50 stale customer snapshots and refreshes them from Stripe. Apply migrations 0012–0013 first. One Beat plus workers is required; no frontend polling is used.
Disabled billing skips the query. Customers with no prior sync come first, followed by snapshots older than five minutes, oldest first. The worker logs failed user IDs after the batch. A batch lookup failure fails the task.

Lifecycle scans bound abandoned leases as well as SMTP failures to five attempts. See [lifecycle mail operations](infrastructure.md#event-policy) for metadata-only CLI recovery and 72-hour recipient erasure.

## Event policy

| Trigger | Recipient and confirmation | Message |
| --- | --- | --- |
| Initial `invoice.paid` | Active local account email; signed matching mode/customer; paid initial invoice with a single complete line whose price matches the current active subscription | Subscription started |
| `customer.subscription.updated` | Active local account email; actual old/new price transition, currently active and no pending update; current provider price still matches | Plan applied |
| `customer.subscription.deleted` | Active local account email; canceled for cancellation_requested and no replacement nonterminal subscription | Plan changed to Free |
| Account deletion | Email captured from the authenticated account; deletion proof verified; outbox and user deletion in one DB transaction | Account deleted |

Cancellation **reservation**, restoration, payment failure, authentication required,
renewal, a return URL, pending upgrades and unknown prices do not send app lifecycle
mail. These remain state synchronization inputs where documented in the billing guide.
An invoice with missing/ambiguous/truncated lines or a stale initial price is suppressed;
Stripe's financial receipt remains authoritative. Complex billing products require a
separate policy before enabling lifecycle mail for them.

Stripe owns financial receipts, renewal reminders and failure/action-required recovery.
The app owns the above account/plan notices. Review Dashboard customer email and revenue
recovery switches before launch; they are account settings, not guaranteed defaults.
If enabling provider cancellation notices, choose one owner for completion messaging.
The application does not attempt to disable provider emails through the API. See Stripe
[receipts](https://docs.stripe.com/receipts) and
[customer emails](https://docs.stripe.com/billing/revenue-recovery/customer-emails).

Billing language is the first supported `ko`/`en` entry (including region suffixes) in
the current Stripe Customer `preferred_locales`, otherwise English. It is captured in
the encrypted payload at reservation. Configure that preference on the provider customer;
changing the app's display language alone does not persist it to Stripe. Deletion uses
the confirmed request's Accept-Language. Both subjects, HTML, plaintext and CTA/fallback
links are localized: billing points to `/settings?section=billing`, deletion to `/home`.
Deletion proof-code mail is separate and has no completion CTA.

## Consistency and deduplication

`NotificationQueue` wakes the existing Celery `b4fastapi.notifications.drain` task with an
empty broker payload; NotificationDelivery and existing branded templates perform delivery.
Beat scans every minute, so broker wake-up failure does not lose committed reservations.
Run one Beat and a worker. SMTP delivery never occurs in an HTTP request.

Deletion and reservation commit atomically: a failed outbox insert rolls back deletion.
After commit, Redis cleanup/broker failures cannot restore the user or lose the outbox.
For billing, Stripe and the DB cannot share a transaction: the signed webhook fetches
current provider state, commits synchronization and then inserts the outbox before
acknowledging success. A failure before reservation returns non-2xx for provider redelivery.
There is no direct mutation-to-email dual write. An obsolete event is intentionally
suppressed; Beat repairs subscription state, not missing historical notification events.

Start/end keys are subscription-semantic; applied changes use subscription + event ID,
not seconds-resolution timestamps, so repeated transitions in a second are not collapsed.
Exact event redelivery is deduplicated. Legacy timestamp/price keys are recognized to
avoid replaying historical messages at upgrade. Deploy the producer version consistently;
rolling old/new producers concurrently cannot provide cross-format atomic deduplication.
Distinct Stripe event IDs for the same semantic change can still produce separate notices;
there is no universal exactly-once event or SMTP guarantee. Stripe's
[event-order guidance](https://docs.stripe.com/webhooks#event-ordering) explains ordering
and duplicate handling. Current-state validation suppresses obsolete plan events.

## Retry, retention and access

Each automatic attempt acquires a five-minute lease. At most five claims are made,
including crashed workers that never call completion. SMTP errors back off by
2, 4, 8 and 16 minutes; the fifth failure is terminal. Abandoned fifth leases become
`failed / delivery_unconfirmed`; SMTP exceptions become `failed / delivery_failed`.
Old lease holders cannot overwrite a later claim/result. Logs contain only job ID,
attempt, safe error category and operator identity, never provider exception text or recipients.

Payloads use Fernet authenticated encryption with a domain-separated SHA-256 key derived
from SECRET_KEY. New deletion messages retain only email and locale inside the cipher;
billing also retains greeting name and plan label. No user FK is required after deletion.
Only API/worker processes and trusted deployment operators with DB/key access may read
this storage; restrict DB accounts, filesystem, logs and backups accordingly. Broker
messages contain neither recipient nor ciphertext.

Success or disabled delivery immediately clears ciphertext. Other recipients expire
72 hours after reservation, including failed jobs; every scan erases expired payloads.
No delivery or manual retry is permitted beyond the deadline. Physical erasure occurs
on the next scan, so a stopped Beat/worker delays deletion; monitor the scan and run it
after recovery. Backup copies follow the deployment's restricted backup retention policy;
this worker cannot erase external backups. Drain pending mail before rotating SECRET_KEY.

Opaque dedupe IDs and kind/state/attempt/error/expiry metadata are retained indefinitely
without recipient payload, so historical event replay cannot regenerate erased recipients.
Explicit retry resets the attempt budget but **never** extends the original expiry.
Operator log retention is deployment-owned; export these logs to retain retry history.
SMTP acceptance followed by worker death can duplicate delivery; inspect mail-provider
logs before retrying an ambiguous failure.

## Operator commands

From the repository root (read-only list; retry changes one retained failure):

```sh
cd src/backend
uv run python -m app.cli.manage_notifications list --limit 50
uv run python -m app.cli.manage_notifications retry <64-character-notification-id>
```

List returns only safe metadata, at most 100 rows ordered newest expiry first. Retry
rejects disabled email, invalid IDs, expired/erased/sent/skipped/pending/sending records.
It logs the OS operator and result, commits pending state, then the next Beat scan
publishes delivery. The command never decrypts a payload or sends SMTP directly.
This is the same deployment-operator boundary as the role CLI, not an application
manager/admin permission. No user, manager or admin HTTP endpoint for cross-account
mail inspection/retry is introduced. Do not grant shell/DB access through app roles.

Email-disabled queueing is a no-op. Already-queued deliveries are skipped and erased;
account deletion remains protected by its existing email-code requirement and is blocked
when email is disabled. SMTP/broker/worker outages after completed domain work never
undo that work. Unknown-key decryption failures consume the bounded delivery budget.

## Object storage providers

Select **local**, **s3**, **r2** or **supabase** with `OBJECT_STORAGE_PROVIDER`.
The three remote choices share an S3 transport, with different defaults and required
settings. Configuration lives in `app/infrastructure/object_storage/config.py`; `.env.example` in
`src/backend` and `docker` contains every key. Existing `.env` files are not rewritten.
This implements the backend foundation for #108. Profile photos still use the
existing API/Base64 storage until domain integration; no new public file API exists.

## Configuration

Restart the API after changing settings. The app validates configuration, creates
one provider during lifespan, binds it to `request_storage` for each request,
and closes it on shutdown or subsequent startup failure. No buckets are created,
no ACL is changed, and remote errors never fall back to local storage. Startup must
pass `check_connection()` before serving: local creates a unique temporary file,
writes/reads its contents and deletes it; remote performs read-only `HeadBucket`.
An INFO log identifies the provider and success; a sanitized ERROR identifies the
provider and normalized failure code, and aborts startup. No endpoint, local path,
credentials or payload is logged. Clients close even when the probe fails.

For S3, HeadBucket requires bucket-level access (typically `s3:ListBucket` in AWS),
separately from GetObject/PutObject/DeleteObject permissions. Bucket probe success
is **not** evidence of object write/delete permission; verify those separately before
rollout. No test object is created remotely. AWS credential resolution may contact
role/metadata endpoints. Non-HTTP workers using the factory directly must explicitly
call `check_connection()` if they need the same startup evidence.

| Variable | Meaning/default |
| --- | --- |
| `OBJECT_STORAGE_PROVIDER` | `local` (default), `s3`, `r2`, `supabase` |
| `OBJECT_STORAGE_LOCAL_ROOT` | Absolute private directory; unset/empty env uses `src/backend/data/object-storage` |
| `OBJECT_STORAGE_MAX_BYTES` | Per put/get limit, 8 MiB default; 1 byte–100 MiB |
| `OBJECT_STORAGE_TIMEOUT_SECONDS` | S3 connect/read timeout, 10 seconds default; 1–120 |
| `OBJECT_STORAGE_S3_BUCKET` | Existing bucket, required for remote providers |
| `OBJECT_STORAGE_S3_ENDPOINT_URL` | Empty for AWS; required for R2/Supabase; no credentials/query/fragment; production requires HTTPS |
| `OBJECT_STORAGE_S3_REGION` | Required for S3/Supabase; R2 uses `auto` |
| `OBJECT_STORAGE_S3_ACCESS_KEY_ID` | Paired with secret; required for R2/Supabase |
| `OBJECT_STORAGE_S3_SECRET_ACCESS_KEY` | Secret, never sent to frontend |
| `OBJECT_STORAGE_S3_SESSION_TOKEN` | Optional AWS temporary token with explicit paired credentials |
| `OBJECT_STORAGE_S3_ADDRESSING_STYLE` | `auto`, `path`, `virtual`; auto resolves to path for R2/Supabase, SDK auto for S3 |

Local (no account required):

```dotenv
OBJECT_STORAGE_PROVIDER=local
OBJECT_STORAGE_LOCAL_ROOT=
```

AWS S3 (role/default SDK credential chain; keys may also be set explicitly):

```dotenv
OBJECT_STORAGE_PROVIDER=s3
OBJECT_STORAGE_S3_BUCKET=my-private-bucket
OBJECT_STORAGE_S3_REGION=ap-northeast-2
OBJECT_STORAGE_S3_ENDPOINT_URL=
OBJECT_STORAGE_S3_ACCESS_KEY_ID=
OBJECT_STORAGE_S3_SECRET_ACCESS_KEY=
OBJECT_STORAGE_S3_SESSION_TOKEN=
```

Cloudflare R2 (account endpoint only, **no bucket path**; a bucket URL is rejected
at startup to prevent the SDK from appending the bucket twice):

```dotenv
OBJECT_STORAGE_PROVIDER=r2
OBJECT_STORAGE_S3_ENDPOINT_URL=https://ACCOUNT_ID.r2.cloudflarestorage.com
OBJECT_STORAGE_S3_BUCKET=my-private-bucket
OBJECT_STORAGE_S3_REGION=auto
OBJECT_STORAGE_S3_ACCESS_KEY_ID=REPLACE_WITH_R2_S3_KEY
OBJECT_STORAGE_S3_SECRET_ACCESS_KEY=REPLACE_WITH_R2_S3_SECRET
```

Supabase Storage:

```dotenv
OBJECT_STORAGE_PROVIDER=supabase
OBJECT_STORAGE_S3_ENDPOINT_URL=https://PROJECT_REF.storage.supabase.co/storage/v1/s3
OBJECT_STORAGE_S3_BUCKET=my-private-bucket
OBJECT_STORAGE_S3_REGION=REPLACE_WITH_PROJECT_S3_REGION
OBJECT_STORAGE_S3_ACCESS_KEY_ID=REPLACE_WITH_SUPABASE_S3_KEY
OBJECT_STORAGE_S3_SECRET_ACCESS_KEY=REPLACE_WITH_SUPABASE_S3_SECRET
```

Copy Supabase's exact endpoint, region and **S3 credentials** from Storage settings;
anon/service-role API keys are not S3 keys. These server credentials must never be
exposed to the browser; modules enforce per-user access. Use `s3` plus a
custom endpoint for another S3-compatible vendor. HTTP endpoints are allowed only
in development for local emulators. TLS verification remains enabled.

## Contract and ownership

`infrastructure/object_storage/base.py` defines `ObjectStorage`, immutable `ObjectMetadata`
(key, byte size, content type), `StoredObject`, and sanitized `StorageError` codes.
Module adapters access `request_storage` from `app/infrastructure/object_storage/provider.py`. Non-HTTP
workers can use `await create_object_storage(storage_config)` with `try/finally close()`.
Do not instantiate provider SDKs in routers or models.

- `put(key, bytes, content_type)` returns metadata and replaces a same-key object.
- `get(key)` returns bounded bytes and metadata; `stat(key)` reads metadata only.
- `check_connection()` performs the startup probe described above.
- `delete(key)` succeeds when the object is already absent. Missing buckets and
  permission failures remain failures. S3 bucket versioning can leave historical
  versions/delete markers: deletion is not a guarantee of physical erasure.
- Keys use a portable ASCII path subset, up to 512 characters. No absolute paths,
  empty/dot segments, backslashes, percent escapes or arbitrary external URLs.
- Content type is a plain MIME type (no parameters), at most 255 characters.
  It is caller metadata, **not** actual image/content validation.
- `NOT_FOUND`, `ACCESS_DENIED`, `UNAVAILABLE`, `TOO_LARGE`, `INVALID_INPUT`,
  `CORRUPT_OBJECT`, `CLOSED` have sanitized messages. Domains translate these into
  their own HTTP error contract; raw SDK errors/body/credentials are not logged here.
- Blocking I/O runs through Starlette's bounded thread pool. Remote calls use
  standard retries, at most three attempts and per-connect/read timeouts, not a
  total operation deadline. Cancellation/timeouts can leave a completed remote
  write; they do not roll back I/O. Same-key races are last completed write wins.
- No transaction with the application DB, listing, multipart streaming, presigned
  URL, public URL, bucket provisioning or ACL interface is added in this phase.
  Private reads must pass through a future authenticated domain endpoint. Do not
  mount the local directory as public static files.

## Local persistence and deployment

Local storage hashes logical keys into flat filenames and stores a versioned
private record (4-byte header length, JSON metadata, then raw bytes) in each file.
A single temporary-file/fsync/atomic-replace operation avoids mismatched sidecars
and partial reads; no Base64 encoding is used. Object reads reject symlinks and
nonregular files. The configured root and parent directories must be controlled by
the operator, never writable by untrusted users. The backend targets macOS/Linux
POSIX filesystems (`O_NOFOLLOW`); hostile shared directories are not supported.
Atomic replacement is not a cross-machine lock or full power-loss durability guarantee.

Docker Compose mounts `object_storage_data` into the API and Celery worker at
`OBJECT_STORAGE_LOCAL_ROOT` (default `/var/lib/b4fastapi/objects`). Both services use
the same private path. Recreating a container preserves the volume; removing volumes
(e.g. `down -v`) removes data. For standalone workers, configure the same absolute
root/mount. A local named volume is host-local, not shared across independent hosts.
Back up this directory/volume separately from the database and restore both together.
Never store uploads in frontend build output or the image's disposable filesystem.

Changing provider/bucket/root **does not migrate objects**. Future domains should
persist stable object keys plus sufficient storage-location identity, not temporary
signed URLs. Profile integration must define image validation, unique keys, DB failure
compensation, concurrent replacement, old-object cleanup, account deletion, and old
Base64/OAuth URL compatibility before switching existing account data.

## Verification and provider limits

Tests use real temporary local directories and botocore Stubber/SDK configuration.
They cover persistence, corruption, path safety, races, limits, error mapping, response
stream closing, provider settings and lifespan/DI cleanup. No live AWS/R2/Supabase
account was used for write/delete tests. A read-only HeadBucket check on the user-configured
R2 bucket passed after removing a duplicated bucket path from the endpoint; running
server logs and `/ping` confirmed recovery. AWS/Supabase live checks remain unrun.
Before rollout, use a dedicated bucket and test put/stat/get/
delete with least-privilege credentials; record results per vendor. Do not treat mock
checks or successful client creation as verified cloud connectivity.

S3 compatibility is a subset, not identical ACL/versioning support. This adapter uses
SigV4 and optional checksum behavior only when required for portability. References:
[AWS SDK configuration](https://docs.aws.amazon.com/boto3/latest/guide/configuration.html),
[R2 compatibility](https://developers.cloudflare.com/r2/api/s3/api/),
[Supabase compatibility](https://supabase.com/docs/guides/storage/s3/compatibility),
[Supabase S3 authentication](https://supabase.com/docs/guides/storage/s3/authentication).

## Notification inbox

Signed-in users open `/notifications` from the profile menu. Lists, unread filters, pagination and individual/bulk read actions are scoped to the current authenticated user (bearer token or owner API key), including admins. No public demo access or creation endpoint exists.

`inbox_notifications` stores durable user-facing records separately from the mail outbox. Internal producers add records in their domain transaction; email is not required. This PR provides the inbox foundation; inquiry producers are connected in a separate inquiry PR.

After commit, `inbox.changed` SSE invalidates data without broadcasting message content. Reconnect and focus reload authoritative SQL state. Bulk read uses the snapshot high-water ID to preserve newly arriving unread records. Account deletion cascades inbox records. Apply Alembic migrations through 0018 when deploying; container images are not built automatically.

Empty/loading states are centered in a 240px content area, matching the admin collection state. Email and OAuth signup create a welcome record in the same transaction. Confirmed subscription starts and applied plan changes use the validated Stripe webhook, deduplicated by a unique delivery key, even with email disabled. Existing accounts are not backfilled. No browser popup or payment is simulated.

Opening Inbox preserves the originating sidebar family, like Profile. The profile dropdown places Inbox directly after Profile with a trailing count badge (99+ display cap). The inbox reuses the admin table: row checkboxes and a mixed-state header checkbox select only the visible page. Bulk read/delete act on an explicit bounded list of owned IDs. Details opens the complete notification in the shared modal and marks it read. The detail modal only provides Close; deletion is available from the list selection toolbar and requires confirmation. Filter/page refresh keeps the previous table visible with actions disabled until the response arrives, without replacing it with a loading screen. Migration 0020 erases deleted titles/bodies/action paths while retaining delivery-key tombstones, preventing webhook retries from recreating removed billing notifications. Deleted records are excluded from lists, counts and reads.

## Support inquiries

Signed-in users open Settings → Support (`/settings?section=support`) to create private text inquiries and read replies. Administrators use `/admin/inquiries` to list all inquiries, reply and set Open, In progress or Closed. Managers have only their own user access. The public admin demo never includes real support data. `/demo/admin/inquiries` reuses this screen with localized synthetic inquiries and replies, no inquiry API reads/writes, and no reply/status actions. It is available only when demo mode is enabled.

API routes live under `/api/v1/inquiries`: list/create, `/{id}` detail, `/{id}/messages` replies, admin-only `/admin` list and `/{id}/status` changes. All reads and responses are no-store. Owner/admin authorization is checked on the server; unrelated IDs return 404. Subject/body limits are 160/4000 characters; threads allow 200 messages. Closed threads reject new replies; admins can reopen them.

Client request UUIDs deduplicate retrying the same create/reply. User/thread locks serialize writes on PostgreSQL. Inquiry changes and inbox entries commit atomically; existing `inbox.changed` SSE carries no content and only refreshes authoritative data. Receipt notifies the owner and active admins; replies notify the other side; status changes notify the owner. Email is not required. There are no attachments or external email forwarding.

Apply migration 0019. Account deletion cascades owned inquiries; deleted administrator identity is removed from retained replies. No container image build is required by the development workflow.

Successful inquiry creation shows the shared confirmation toast. Requesters use “Additional message / Send additional message”; only administrators see “Reply message / Send reply”. Failed sends preserve the draft and do not show success feedback.
