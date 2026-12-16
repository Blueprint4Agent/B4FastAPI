import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import asdict

from app.common.health import DependencyCheck, DependencyProbe, IntegrationMonitor, StatusProbe
from app.common.observability import OperationObserver
from app.infrastructure.database.interface import OpenSession
from app.infrastructure.database.provider import get_engine
from app.infrastructure.mail.provider import mail_transport
from app.infrastructure.object_storage.provider import request_storage, storage_connection
from app.infrastructure.observability.health import check_dependencies
from app.infrastructure.observability.integration_health import INTEGRATION_HEALTH
from app.infrastructure.observability.service import observe_service
from app.infrastructure.observability.startup_checks import STARTUP_CHECKS, StartupCheck
from app.infrastructure.redis.interface import RedisSource
from app.infrastructure.redis.provider import cache_connection


class CachedIntegrationMonitor(IntegrationMonitor):
    async def check(self, name: str, enabled: bool, probe: Callable[[], Awaitable[None]]) -> dict:
        result = await INTEGRATION_HEALTH.check(name, enabled, probe)
        return result.model_dump()


class SystemProbe(StatusProbe):
    def __init__(self, check_dependencies: DependencyProbe):
        self._check_dependencies = check_dependencies

    async def read(
        self,
        *,
        email_enabled: bool,
    ) -> dict:
        storage = request_storage.get()

        async def storage_probe() -> None:
            if storage is None:
                raise RuntimeError("Storage is not initialized")
            await storage.check_connection()

        checks, email_check, storage_check = await asyncio.gather(
            self._check_dependencies(),
            INTEGRATION_HEALTH.check("email", email_enabled, mail_transport.check_connection),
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
                    **asdict(checks["database"]),
                ),
                dict(
                    id="cache",
                    technology="memory" if in_memory else "redis",
                    host=cache_host,
                    port=cache_port,
                    **asdict(checks["redis"]),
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


class SystemDependencies(DependencyProbe):
    def __init__(self, open_session: OpenSession, redis: RedisSource):
        self._open_session = open_session
        self._redis = redis

    async def __call__(self) -> dict[str, DependencyCheck]:
        return await check_dependencies(self._open_session, self._redis)


def provide_operation_observer() -> OperationObserver:
    return observe_service
