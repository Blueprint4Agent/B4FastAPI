# Commit Title

refactor(config): move shared settings out of core

# Changed File Scope

Backend configuration, runtime HTTP adapters, application imports, Alembic, deployment script, checks, tests and bilingual guides.

# Reason

Give shared settings a stable home independent of core and separate ASGI handling from environment configuration.

# Design

Move settings and URL normalization to common/config. Move middleware and packaged asset handling to routers. Update imports and the verification fixture. Remove the Session adapter exception for importing global settings.

## Configuration ownership follow-up

Split environment loading by infrastructure responsibility, inject policy values and technical adapters at composition boundaries and remove the global settings dependency from services, models, routers and use cases. Preserve configuration names, signing validation, runtime feature gates, worker behavior and deployment preflight. Guard the boundaries with architecture tests.

# Verification Plan

Run make verify-plan, make verify, focused base path and import checks, and scan tracked code for stale paths.

# Impact

Preserve environment names, defaults, public paths, resource ownership and API contracts. Internal Python imports change. No migration.

# Loop Alignment

Request prefix and static serving code relocate. Worker and persistence adapters receive scoped configuration. Event payloads and task scheduling remain unchanged. No frontend source or desktop changes.

# Verification

- Initial relocation passed 35 focused checks. The subsequent ownership split exposed a hardcoded welcome fixture and outdated Redis test patch. Both were corrected and all 18 focused checks passed.
- Compared all 111 fields against main in the local environment across 13 configuration objects. No missing keys or value differences. Celery broker, OAuth providers, CORS origins and SMTP and OAuth validation results matched.
- Final make verify-plan and make verify against 92cb135 passed for backend, deployment, governance and harness scope. Backend pytest reported 574 passed, 17 warnings in 68.28s (0:01:08). All seven architecture checks passed, including disallowed environment reads and configuration imports. Environment contract, lint, formatting, initialization and API contracts passed.
- Reviewed process wiring, provider injection, repository ownership, guard ordering and worker paths. No changes to domain error mapping or transactions. git diff --check passed.
- No live deployment, external provider or browser run. Local tests cover the affected adapters and HTTP contracts. No frontend source changed.
