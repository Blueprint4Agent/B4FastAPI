# Deployment runbook

Start with [deployment configuration](../DEPLOY.md).

## Monolithic server deployment

This is the initial production topology: browser → optional Cloudflare DNS/proxy →
Caddy HTTPS → one FastAPI container serving `/api/v1`, `/config` and the built React
SPA. PostgreSQL/Redis and optional mail workers run privately beside it, or the app
connects to existing external services. There is no separate frontend server.
Cloudflare DNS/proxy is the edge in this topology; the Docker origin still needs a
server such as AWS EC2. Frontend/backend separation and nginx configurations are
future work, not required for this monolith.

## 1. Prepare the server

Use a Linux host with Docker Engine and the Compose plugin, Python 3, Git and Make.
Compose must support `up --wait --wait-timeout` and `run --pull never`. Node, uv and
Python application dependencies are installed inside the Docker build. Allocate
persistent disk for Docker volumes and enough memory/disk for builds; use a tested
prebuilt image when the production host should not compile assets. Build/pull an
image matching the server's CPU architecture (for example EC2 arm64 vs amd64).

For AWS, assign a stable public address and configure security-group ingress for
TCP 80/443. Restrict SSH to operator addresses or use your configured management
channel. Do not open app port 8000, PostgreSQL 5432, Redis 6379 or observability
ports to the Internet. Review the [AWS security-group guide](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/security-group-rules-reference.html).

Create an A record (and an AAAA record only when IPv6 is actually configured) for
your hostname. For Cloudflare, initially use DNS-only to verify direct origin TLS;
after successful certificate issuance, enable the proxy if desired and use
[Full (strict)](https://developers.cloudflare.com/ssl/origin-configuration/ssl-modes/full-strict/).
Keep the origin certificate valid and its renewal challenge reachable. Do not use
Flexible mode with an HTTPS-redirecting origin. Avoid cache-everything rules on
`/api/*`, `/config`, `/health/*`, authenticated pages and SSE. Check login, OAuth,
webhooks and streaming again through Cloudflare; edge policies may affect them.

## 2. Initialize a fresh installation

```sh
git clone --recurse-submodules https://github.com/Blueprint4Agent/B4FastAPI.git
cd B4FastAPI
make docker-init PUBLIC_DOMAIN=app.example.com
```

Replace the example hostname with one you control. Initialization creates only a
**new** `docker/.env`, with mode 0600 and random signing/DB/Redis credentials. It
never prints credentials or replaces an existing file. This is ordinary .env
configuration; secret-file/secret-manager support is not introduced.

Review `docker/.env` on the server before deployment:

- Keep `APP_MODE=production` and `LOGIN_ENABLED=true`.
- Set a stable, installation-specific `COMPOSE_PROJECT_NAME` **before creating
  data**. Do not change it to perform an update; it selects networks/volumes.
- Set `APP_IMAGE` to the release tag you intend to build or deploy. Prefer explicit
  version tags or a registry digest for prebuilt releases, and retain the previous
  image reference for recovery.
  Preflight uses the settings package shipped in the selected image, including the previous package layout.
- The default uses local PostgreSQL and Redis. For existing external services set
  their actual connection values; generated passwords do not modify those services.
- Email/OAuth/Stripe remain disabled until you configure and verify their provider
  settings. External storage also requires its own provider setup.
- For HTTPS the initializer aligns `PUBLIC_DOMAIN`, `APP_BASE_URL`, CORS and the
  public sharing origin, and persists
  `COMPOSE_FILE=docker-compose.yml:docker-compose.https.yml`.

For an existing installation, **do not regenerate keys**. Preserve project name,
credentials and data paths; edit the required values explicitly. The optional
`make docker-env-sync` developer tool requires uv and preserves existing values.
Backing up data and changing database account passwords are separate operations.
`docker-check` is a runtime preflight, not a comment/layout synchronization check.

An alternative file can be selected consistently with
`DOCKER_ENV_FILE=/absolute/path/production.env make docker-check` (and every other
core Docker command). Relative paths resolve from the caller's working directory.
Keep this file outside Git; do not commit `.env` contents. Shell environment values
take precedence in Compose interpolation, so clear stale `COMPOSE_FILE`,
`PUBLIC_DOMAIN`, `APP_IMAGE` overrides when switching deployments.

## 3. Check and deploy

```sh
make docker-check
make docker-deploy
make docker-status
```

`docker-check` resolves the actual Compose configuration without printing it,
rejects unsafe production placeholders and disposable SQLite paths, checks HTTPS
origin alignment, and confirms Docker daemon access. It does not contact external
providers or guarantee DNS/certificate issuance.

`docker-deploy` prepares the image, validates settings **inside that image**, then
waits for each selected stage: local DB/Redis → mail worker when enabled → API →
Caddy when selected. Existing DB/Redis containers are not recreated. App/worker/proxy
recreation can cause brief downtime on this single-instance topology. Do not run
concurrent deployments for the same project. Beat and observability remain opt-in;
if you operate them, update them explicitly with the same release and selected
configuration after checking their task/monitoring requirements.

Success additionally requires HTTP readiness, the expected runtime mode, a served
SPA and JavaScript asset, and blocked metrics/docs/OpenAPI routes behind Caddy. HTTPS
checks use normal certificate verification at the public origin; they do not disable
TLS checks. Each service wait and the HTTP retry window default to 120 seconds;
use `HEALTH_TIMEOUT_SECONDS=180 make docker-deploy` when needed. A failure exits
nonzero, does not report success and does not automatically roll back database
migrations. No image archive is created as a side effect.

Choose how the image is prepared:

```sh
make docker-deploy DEPLOY_SOURCE=build  # default; build this checkout
make docker-deploy DEPLOY_SOURCE=pull   # pull APP_IMAGE; authenticate to registry first
make docker-deploy DEPLOY_SOURCE=local  # use an already built/loaded image
```

For pull/local deployments, the image must contain this blueprint's runtime,
healthcheck and frontend assets. Build-time identity/sharing settings are already
embedded in a prebuilt image; changing .env on the server does not rebuild them.
Use `make docker-export` / `docker load -i <archive>` only for deliberate offline
image transfer. `make docker-build` prepares/validates an image without rollout;
`make docker-up` starts it without forced recreation or external HTTP smoke.

## 4. Operate, update and recover

```sh
make docker-status
make docker-smoke
make docker-logs DOCKER_SERVICE=app
make docker-logs DOCKER_SERVICE=caddy
```

Before an update, record the deployed image identity (`docker-status`), back up
PostgreSQL or SQLite and private object data, and confirm a tested restoration path.
Use the [database backup guide](../src/backend/DB_BACKUP_RESTORE.md). A Docker image
tar is **not** a database or object-data backup. Avoid `down -v`, Docker volume prune,
or changing the project name as an upgrade step.

Update to the reviewed parent revision, run `git submodule update --init --recursive`
to use its pinned child, and review release notes/migrations. Deploy the new explicit
image tag with the same environment/project. Run `docker-smoke`, then verify actual
login/refresh, configured email/OAuth/payment callbacks and SSE in a browser.
The healthcheck does not prove those external user journeys.

If rollout fails, inspect status and bounded logs. Existing infrastructure/data
are retained, but the previous API may already have been replaced. Choose a known
previous `APP_IMAGE` and deploy it with `DEPLOY_SOURCE=pull` or `local` only after
confirming schema compatibility. If a migration is incompatible, follow the tested
backup/restore procedure with writes stopped; do not blindly downgrade the image.
The deployment command never automatically restores databases or deletes volumes.

`make docker-down` stops the selected project and retains named volumes by default;
it is not the normal update command. All core commands honor the selected environment
and its Compose overlay list. See [Compose file selection](https://docs.docker.com/compose/how-tos/environment-variables/envvars/).

## Monolithic deployment under a basePath

A public basePath mounts the complete FastAPI + bundled React application beneath one
URL prefix. The default empty value (or `/`) preserves root deployment. The shared
Nginx server, DNS and TLS certificates remain operator-owned, outside each app stack.
No community/tracker/origin names are embedded in the implementation.

## Docker configuration

Set these public values in the copied project's `docker/.env` (example values only):

```dotenv
APP_BASE_PATH=/my-app
APP_BASE_URL=https://example.com/my-app
CORS_ORIGINS=https://example.com
VITE_PUBLIC_SITE_URL=https://example.com
APP_HOST_PORT=8001
COMPOSE_PROJECT_NAME=my-app
COMPOSE_FILE=docker-compose.yml
```

`APP_BASE_PATH` is the basePath setting. Use an absolute path containing only ASCII
letters, digits, `_`, `-` and single `/` separators; nested paths work. A trailing
slash is normalized away. URLs, query strings, fragments, percent encoding and dot
segments are rejected. CORS and `VITE_PUBLIC_SITE_URL` remain **origins without paths**.
The backend relocates generated sharing/discovery URLs to runtime `APP_BASE_URL`.

Build the runtime-capable application image once, then reuse it:

```sh
make docker-build
DEPLOY_SOURCE=local make docker-deploy
```

`APP_BASE_PATH` is **runtime-only**. FastAPI supplies the base URL and path metadata
in HTML before JavaScript runs. Relative JS/CSS chunks remain identical. No separate
frontend server is needed. To change `/my-app` to `/another-app`, update
`APP_BASE_PATH`, `APP_BASE_URL` and the Nginx fragment, then run
`DEPLOY_SOURCE=local make docker-deploy` to recreate with the existing local image.
A simple `docker restart` does not load edited Compose environment files. This is
startup configuration, not a live setting. The default `make docker-deploy` builds;
use `DEPLOY_SOURCE=local` explicitly when reusing an existing image.

The same image can run simultaneously in independent Compose projects at
`/community`, `/tracker`, and `/origin`, with different runtime settings and ports.
Each fork still needs its own build when application code changes. Upgrading an old
fixed-path image to this runtime-capable version requires one new image; subsequent
path changes do not. Legacy fixed-path artifacts remain validated against their build
path, and old root artifacts without a manifest remain compatible.

Do not enable the root-only Caddy HTTPS overlay for this topology. Keep each app's
Compose project, secrets and persistent data independent. The image can be shared
when application code is identical. App ports bind
loopback by default. If Nginx runs in a container, use a private shared Docker network
and the app's unique network alias on port 8000; `127.0.0.1` there means the Nginx
container, not the host. Do not publicly expose the upstream app ports.

## External Nginx

The supplied `docker/nginx/app-location.conf.template` is a reusable **server-block
fragment**, not an entire host/TLS configuration. Render one fragment per application:

```sh
export APP_BASE_PATH=/my-app
export APP_UPSTREAM=127.0.0.1:8001
envsubst '${APP_BASE_PATH} ${APP_UPSTREAM}' \
  < docker/nginx/app-location.conf.template > /tmp/my-app.locations.conf
```

Use a canonical nonempty path without a trailing slash in this fragment. Explicitly
listing the envsubst variables preserves Nginx variables such as `$http_host`.
Include the rendered fragment inside the existing `server` listening on HTTPS;
validate with `nginx -t` before reloading your Nginx service. DNS points the public
hostname to that server. Root deployments can use the existing root proxy setup.

The trailing slash in `proxy_pass` is required: `/my-app/api/v1/...` must reach the
upstream as `/api/v1/...`. FastAPI restores the external path for routing/redirect
URL generation. Do **not** additionally set Uvicorn `--root-path`, preserve the prefix
upstream, or rely on an untrusted `X-Forwarded-Prefix` header. Configure Uvicorn's
forwarded-header trust for the actual proxy address/network (especially container
networks), so OAuth callback URLs retain HTTPS. Set `FORWARDED_ALLOW_IPS` in
`docker/.env` to the actual private proxy IP or CIDR; its default is `127.0.0.1`.
Do not use `*` on an externally reachable upstream. Trust only a private proxy boundary.
The fragment streams SSE without buffering and keeps docs/metrics private. It does
not install DNS, certificates or a shared Nginx service for you.

## Local/manual monolithic packaging

Build and package without a path-specific frontend setting:

```sh
make frontend-package
```

Set `APP_BASE_PATH=/my-app` and the matching `APP_BASE_URL` in the backend environment,
then start the backend. Access it through the prefix-stripping proxy. A separate Vite
dev server uses `VITE_BASE_PATH` in `src/frontend/.env`; set `VITE_API_BASE_URL` to the
public **proxied** backend URL including its prefix. API-only development does not
require a frontend manifest. Desktop assets normally stay at `/`; configure their
`VITE_API_BASE_URL` to the remote backend URL including its public prefix.

## Authentication and validation

Browser storage keys and refresh cookie names are scoped by the canonical path.
Cookies are set and deleted at `<basePath>/`. Root deployments retain existing names
and keys. Changing the path requires signing in again; root session data is never
silently imported. Paths on one origin are not security isolation or shared sign-on.
Use independent secrets and data stores for independent applications.

Email links derive from `APP_BASE_URL`. Register OAuth callbacks including the prefix,
for example `https://example.com/my-app/api/v1/auth/oauth/google/callback`. Configure
Stripe return/webhook URLs with the prefix too when enabling billing; provider setup
is not automatic. Endpoint paths in the typed API contract remain app-relative.
The contract's documented cookie names describe the default root deployment.

Verify the public prefix redirect, a direct `/my-app/home` refresh, lazy routes, images,
`/my-app/config`, login/refresh/logout and SSE. Check another app's login remains
intact. Missing API/assets must remain 404 instead of returning the SPA. Internal
health checks still use `/health/ready`. `make docker-smoke` checks the direct upstream
and packaged assets; it does not certify an operator-owned external Nginx/TLS setup.

Public discovery documents, canonical links and sitemap entries use the configured
prefix. `/robots.txt` is origin-wide: the shared gateway owner must aggregate policy
and sitemap references at the domain root. A prefixed robots.txt is only a generated
artifact, not crawler policy for the whole hostname. Optional IndexNow submissions
must likewise be coordinated at the gateway; leave INDEXNOW_ENABLED=false for this
topology until its domain ownership configuration is established.

Run `make base-path-deployment-test` to build one disposable image and reuse it at two runtime paths and verify real
Nginx routing, browser navigation, SSE and cross-app session isolation. Requires Docker,
installed frontend dependencies and Playwright Chromium; test containers/networks/images
are cleaned up. Existing application stacks and volumes are untouched.

## Environment updates and logs

Run `make env-check` or `make docker-env-check` before updating an installation.
Use `make env-sync` for development or `make docker-env-sync` for deployment.
Review the backup and generated defaults. Keep local secrets out of version control.

For optional Loki logs, set `LOGS_ENABLED=true` and point `OTEL_EXPORTER_OTLP_ENDPOINT`
at the collector (`http://localhost:4317` on the host or `http://otel-collector:4317`
inside Docker by default). Start `make docker-observability-up`, restart the app and
check Grafana Explore with the Loki data source. Tracing is configured separately.

## Startup and shutdown display

The API defaults to `STARTUP_DISPLAY=auto`. Interactive terminals at least 76
columns wide show a cyan B4A banner, service icons and a live status panel.
The header identifies Mode: Development/Production from APP_MODE and Login:
Enabled/Disabled from LOGIN_ENABLED. Disabled login adds Bootstrap session;
APP_ENV is a telemetry label and does not determine the runtime mode.

Set `STARTUP_DISPLAY=plain` for plain logs. Never print credentials or provider errors.

## Public pages and build

Keep the existing app at /home. The optional /about/ and /about/ko/ introductions
contain static English/Korean content, setup commands, screenshots and documentation
links. They reuse home styling and remain readable without JavaScript. App pages
are noindex in this mode; only the public introduction URLs enter sitemap.xml.
Canonical/hreflang describe the two languages. robots.txt allows search crawlers
and blocks GPTBot/ClaudeBot. This policy is not authentication or universal training
exclusion. The public manifest contains content hashes for IndexNow change detection.

Local default-brand development serves both /about/ paths at the normal Vite origin,
without a separate preview port or build. Development pages are noindex and omit
canonical links. Custom identity builds do not publish B4A introduction content.

For a source-built server, after merging and updating the checkout/submodule, set
these public build values in docker/.env:

```dotenv
VITE_PUBLIC_DISCOVERY=true
VITE_PUBLIC_SITE_URL=https://blueprint4agent.org
```

Run `make docker-check` and `make docker-deploy` using the existing Compose overlays.
The default deployment builds an image, updates containers and checks readiness.
Do not run a second redundant build. For prebuilt images, use the manual Build
workflow's public_site_url/public_discovery inputs, publish the reviewed revision,
and deploy that exact image through the existing image/pull workflow. A container
restart alone does not change compiled HTML. Generic downstream projects must not
enable B4A-specific publication; use their own public content instead.

After deployment verify real HTTP 200 HTML at /about/ and /about/ko/, text/plain at
/robots.txt and XML at /sitemap.xml. Check canonical origin, reciprocal language
links, screenshot/CSS loading and anonymous access. Missing /about/ URLs and static
files must remain 404, even with Accept: text/html, rather than SPA fallback. Existing
/home, /login and extension-free application routes retain their fallback.

## IndexNow (optional, disabled by default)

Generate a public ownership key (for example `python3 -c 'import uuid; print(uuid.uuid4().hex)'`).
Set VITE_INDEXNOW_KEY in docker/.env and rebuild. This key is intentionally public,
not an API credential. The built /<key>.txt must return that same value.

First inspect a dry run against the deployed origin:

```bash
python3 scripts/indexnow.py --origin https://blueprint4agent.org --key YOUR_PUBLIC_KEY
```

Add `--submit` to submit manually. Set `INDEXNOW_ENABLED=true` in docker/.env to
invoke the same submission after successful `make docker-deploy` smoke checks.
It downloads the deployed manifest, compares it with docker/.indexnow/accepted.json,
validates sitemap/key/canonical pages and submits only added, changed or deleted
public URLs. Removed URLs must return 404/410. HTTP 200/202 advances the local
accepted-submission state, not an indexing ledger; failures preserve it for retry.
No changes means no request. Keep the state for subsequent deployments; losing it
causes the current public URLs to be treated as new. Use a separate --state path
per origin. A notification failure fails the command after deployment; it does not
roll back healthy containers. Retry the submission command after resolving it.
No automatic push, PR, scheduled Actions or Google Indexing API calls are added.
