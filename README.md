# Blueprint4FastAPI

A FastAPI + React blueprint with authentication, typed API contracts and a repeatable
workflow for agents and developers. Start with shared application patterns, then adapt
the product identity and domain logic to your service.

[Quick start](#quick-start) · [New project setup](notes/project-setup.md) · [Deployment](notes/deploy.md) · [한국어](notes/ko/README.md)

![B4A component library running locally in development mode](notes/assets/showcase-en.png)

*Actual local development showcase. No customer accounts or external integrations are used.*

| Included foundation | Configuration boundary |
| --- | --- |
| FastAPI, SQLAlchemy, Alembic and typed React API clients | Domain logic and production database settings belong to your service |
| [Read-only queries](notes/architecture.md#read-only-queries) for cross-module lists | Grant schema access per query and keep write decisions in modules |
| Accounts, roles, profile, API keys and realtime refresh | Email, OAuth and Stripe require provider credentials and configuration |
| Shared UI, English/Korean text, theme and component showcase | Customize identity with project.json; showcase is development-only |
| Docker packaging, readiness, persistent storage and optional HTTPS | Configure domain, secrets, backups and deployment-specific validation |
| Agent guides, local hooks and contract/browser tests | GitHub workflows are manual; local checks are not server-side enforcement |
| Optional Tauri desktop shell using the same React app | Backend hosting, signing and distribution are separate tasks |

## Quick Start

Install Git, Make, Python 3.11+, uv, Node.js 24 and npm. Local defaults use SQLite
and in-memory Redis; Docker deployment additionally requires Docker/Compose.

```bash
git clone --recurse-submodules https://github.com/Blueprint4Agent/B4FastAPI.git
cd B4FastAPI
```

1. Initialize env files:

```bash
make init
```

2. Run backend (local development):

```bash
make backend-install
make backend-dev
```

3. Run frontend (local development):

```bash
make frontend-install
make frontend-dev
```

4. Open:

- Backend API docs: `http://localhost:8000/docs`
- Frontend app (Vite): `http://localhost:5173`

Run `make verify-plan` to inspect scope and `make verify` to run checks. See `make help` for all targets.

## Developer guides

- [Agent rules](AGENTS.md)
- [Verification, hooks and submodules](notes/development.md)
- [Architecture and pagination](notes/architecture.md)
- [Accounts, permissions and CSRF](notes/authentication.md)
- [Billing and subscriptions](notes/billing.md)
- [Workers, notifications and storage](notes/infrastructure.md)
- [Server operations and discovery](notes/deployment.md)
- [B4React integration](notes/frontend.md)
- [Backend commands](src/backend/README.md)
- [Backend engineering](src/backend/BACKEND.md)
- [Backend tests](src/backend/TEST.md)
- [Database recovery and migrations](src/backend/DB_BACKUP_RESTORE.md)
- [API contract](notes/contracts.md)

## License

Original project material is available under the [MIT License](LICENSE).
Retain the copyright and permission notice when redistributing copies or substantial
portions. Third-party dependencies, data and brand assets retain their own notices;
see the [profile-location data notice](src/backend/app/modules/user/profile/domain/profile_location.LICENSE.txt).
The pinned B4React repository maintains its own license and asset notices.
