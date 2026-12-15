import asyncio
from collections.abc import Awaitable, Callable

from app.common.health import DependencyProbe
from app.common.providers.database import get_engine
from app.common.providers.mail import mail_transport
from app.common.providers.redis import cache_connection
from app.common.providers.storage import request_storage, storage_connection
from app.config.runtime import application_config, billing_config, mail_config, oauth_config
from app.infrastructure.observability.integration_health import INTEGRATION_HEALTH
from app.infrastructure.observability.startup_checks import STARTUP_CHECKS, StartupCheck

from ..domain.policy import StatusPolicy, StatusReport
from ..domain.ports import DemoEnabled, StatusProbe


class SystemProbe(StatusProbe):
    def __init__(self, check_dependencies: DependencyProbe):
        self._check_dependencies = check_dependencies

    async def read(
        self,
        *,
        email_enabled: bool,
        billing_enabled: bool,
        billing_probe: Callable[[], Awaitable[None]],
    ) -> dict:
        storage = request_storage.get()

        async def storage_probe() -> None:
            if storage is None:
                raise RuntimeError("Storage is not initialized")
            await storage.check_connection()

        checks, email_check, billing_check, storage_check = await asyncio.gather(
            self._check_dependencies(),
            INTEGRATION_HEALTH.check("email", email_enabled, mail_transport.check_connection),
            INTEGRATION_HEALTH.check("billing", billing_enabled, billing_probe),
            INTEGRATION_HEALTH.check("object_storage", True, storage_probe),
        )
        provider, transport, storage_port = storage_connection()
        in_memory, cache_host, cache_port = cache_connection()
        engine = get_engine()
        dialect = engine.dialect.name
        database = (
            dialect if dialect in {"sqlite", "postgresql", "mysql", "mariadb"} else "database"
        )
        return dict(
            in_memory=in_memory,
            integration_checks={
                "email": email_check.model_dump(),
                "billing": billing_check.model_dump(),
            },
            startup_checks={
                name: STARTUP_CHECKS.get(name, StartupCheck(status="unverified")).model_dump()
                for name in ("email", "billing", "oauth")
            },
            connections=[
                dict(id="server", technology="fastapi", status="ok"),
                dict(
                    id="database",
                    technology=database,
                    host=engine.url.host,
                    port=engine.url.port
                    or {"postgresql": 5432, "mysql": 3306, "mariadb": 3306}.get(dialect),
                    **checks["database"].model_dump(),
                ),
                dict(
                    id="cache",
                    technology="memory" if in_memory else "redis",
                    host=cache_host,
                    port=cache_port,
                    **checks["redis"].model_dump(),
                ),
                dict(
                    id="object_storage",
                    technology=provider,
                    status=storage_check.status,
                    latency_ms=storage_check.latency_ms,
                    checked_at=storage_check.checked_at,
                    transport=transport,
                    port=storage_port,
                    probe="local_io" if provider == "local" else "bucket_access",
                ),
            ],
        )


class RuntimeDemoEnabled(DemoEnabled):
    def __call__(self) -> bool:
        return application_config.DEMO_ENABLED


def provide_status_policy() -> StatusReport:
    return StatusPolicy(
        mode=application_config.APP_MODE,
        login=application_config.LOGIN_ENABLED,
        email=mail_config.EMAIL_ENABLED,
        oauth=oauth_config.OAUTH_ENABLED,
        configured=billing_config.STRIPE_ENABLED,
        providers=lambda: list(oauth_config.get_oauth_provider_configs()),
    )
