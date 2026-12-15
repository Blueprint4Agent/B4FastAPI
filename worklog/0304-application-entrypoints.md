# Commit Title

refactor(app): retire core and organize application entry points

# Changed File Scope

Core package retirement, worker commands, HTTP errors, observability, events, backend main, CLI commands, router cookie helpers, tests, Make targets, architecture checks and English/Korean guides.

# Reason

Keep startup and shutdown with the FastAPI application, leave injection and request guards at the app root, and remove the utility package.

# Design

Preserve startup ordering and failure cleanup. Keep HTTP cookie handling with routers. Move operator and contract commands under app.cli and update module invocations. Review core callers and dynamic registrations before removing unused code. Retire core by ownership. Domain errors and event names stay with modules. Routers own HTTP mapping and SSE frames. Infrastructure implements probes, telemetry and realtime transport. Workers own Celery entry points. No schema or authorization change.

# Verification Plan

Check retired import guards, worker discovery, architecture, startup and shutdown, CLI usage, cookie behavior and contracts. Run make verify-plan and make verify against the main merge base.

# Impact

Direct CLI paths change to app.cli and Celery starts with app.workers.app:celery_app. Update any separately managed worker or Beat command. Make targets, HTTP endpoints, cookie names and lifetimes stay stable.

# Loop Alignment

Review auth cookies, lifespan, CLI role audit and mail requeue. Check post-commit notifications, SSE disconnect, Celery task registration and Beat schedules. No frontend logic changes.

# Verification

- VERIFY_BASE=bb2943c make verify-plan and make verify passed all 15 commands, including 25 architecture tests, 631 backend tests, OpenAPI checks and packaging. Unchanged frontend checks reused local receipts including 253 UI tests. Three unawaited Connection._cancel warnings and one argon2 deprecation warning remain.
- Checked all three CLI help commands and compared moved code against HEAD. Cookie behavior and command arguments match. The notification CLI uses the new logger import. Root injection.py and deps.py are unchanged.
- Traced core imports, task registrations and dynamic error lookup. Removed 11 unused re-exports in the first pass. Reviewed startup disposal, router exception mapping, request cookies, role audit and notification recovery. Module repositories retain relational writes. Invalid photos now raise a domain exception. The shared health adapter checks DB and Redis via their interfaces. Worker detection reads current process arguments at display time. No frontend, desktop or UI changes.
- Verified SSE with fakeredis through automatic resolution, including connected, API key deletion, inbox changes and unsubscribe. Celery loaded all four tasks and both Beat schedules without a broker. No live Redis or worker delivery test.
- No live operator writes, external mail delivery or production worker execution because these commands would change real data or send messages. git diff --check passed.
