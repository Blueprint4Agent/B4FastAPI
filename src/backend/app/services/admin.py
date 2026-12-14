import asyncio
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from time import monotonic
from typing import TypeVar, cast

from app.bindings.access import access_policy, demo_user_token
from app.bindings.billing import billing as billing_module
from app.bindings.oauth import provider_names
from app.common.providers.database import get_engine
from app.common.providers.mail import mail_transport
from app.common.providers.redis import cache_connection
from app.common.providers.storage import storage_connection
from app.core.error.admin_exception import AdminErrorCode, AdminException
from app.core.observability.health import check_dependencies
from app.core.observability.integration_health import INTEGRATION_HEALTH
from app.core.observability.service import observe_service
from app.core.observability.startup_checks import STARTUP_CHECKS, StartupCheck
from app.infrastructure.object_storage.base import ObjectStorage
from app.models.admin import (
    AdminConnection,
    AdminEnvironment,
    AdminEnvironmentValues,
    AdminStatusResponse,
)
from app.models.user import Users
from app.services.billing import BillingService
from app.usecases.contracts.account import UserRole
from app.usecases.contracts.user_directory import (
    AdminUserListResponse,
    AdminUserResponse,
    UserRoleStatsResponse,
)


class AdminService:
    @observe_service("admin.demo_users")
    async def demo_users(
        self,
        *,
        page: int,
        page_size: int,
        search: str,
        role: UserRole | None,
        is_active: bool | None,
    ) -> AdminUserListResponse:
        require_demo_enabled()

        async def load() -> list[AdminUserResponse]:
            rows = await Users.list_demo_user_projection()
            items = []
            for row in rows:
                token = demo_user_token(row["id"])
                items.append(
                    AdminUserResponse(
                        id=int(token, 16),
                        name=f"User {token}",
                        email=f"{token}@demo.invalid",
                        role=row["role"],
                        is_active=row["is_active"],
                        is_verified=row["is_verified"],
                        created_at=_demo_day(row["created_at"]),
                        last_login_at=_demo_day(row["last_login_at"]),
                        login_providers=row["login_providers"],
                    )
                )
            return items

        items = await DEMO_SNAPSHOTS.get("users", load)
        require_demo_enabled()
        summary = UserRoleStatsResponse(
            total_users=len(items),
            active_users=sum(item.is_active for item in items),
            admin_users=sum(item.role == UserRole.ADMIN for item in items),
            manager_users=sum(item.role == UserRole.MANAGER for item in items),
        )
        needle = search.strip().casefold()
        filtered = [
            item
            for item in items
            if (not needle or needle in item.name.casefold() or needle in item.email)
            and (role is None or item.role == role)
            and (is_active is None or item.is_active == is_active)
        ]
        return AdminUserListResponse(
            items=filtered[(page - 1) * page_size : page * page_size],
            total=len(filtered),
            page=page,
            page_size=page_size,
            summary=summary,
        )

    @observe_service("admin.demo_status")
    async def demo_status(self, storage: ObjectStorage | None = None) -> AdminStatusResponse:
        require_demo_enabled()

        async def load() -> AdminStatusResponse:
            result = (await self.status(storage)).model_copy(deep=True)
            for connection in result.connections:
                connection.host = None
                connection.port = None
            return result

        result = await DEMO_SNAPSHOTS.get("status", load)
        require_demo_enabled()
        return result.model_copy(deep=True)

    @observe_service("admin.status")
    async def status(self, storage: ObjectStorage | None = None) -> AdminStatusResponse:
        try:
            billing_service = BillingService()
            billing = billing_module.config()

            async def storage_probe() -> None:
                if storage is None:
                    raise RuntimeError("Storage is not initialized")
                await storage.check_connection()

            checks, email_check, billing_check, storage_check = await asyncio.gather(
                check_dependencies(),
                INTEGRATION_HEALTH.check(
                    "email", access_policy().email, mail_transport.check_connection
                ),
                INTEGRATION_HEALTH.check(
                    "billing", billing.enabled, billing_service.check_connection
                ),
                INTEGRATION_HEALTH.check("object_storage", True, storage_probe),
            )
            access = access_policy()
            provider, transport, storage_port = storage_connection()
            in_memory, cache_host, cache_port = cache_connection()
            engine = get_engine()
            dialect = engine.dialect.name
            database = (
                dialect if dialect in {"sqlite", "postgresql", "mysql", "mariadb"} else "database"
            )
            return AdminStatusResponse(
                status="ok"
                if all(check.status == "ok" for check in checks.values())
                and all(
                    check.status in {"ok", "disabled"}
                    for check in (email_check, billing_check, storage_check)
                )
                else "degraded",
                checked_at=datetime.now(UTC),
                integration_checks={"email": email_check, "billing": billing_check},
                startup_checks={
                    name: STARTUP_CHECKS.get(name, StartupCheck(status="unverified")).model_copy()
                    for name in ("email", "billing", "oauth")
                },
                connections=[
                    AdminConnection(id="server", technology="fastapi", status="ok"),
                    AdminConnection(
                        id="database",
                        technology=database,
                        host=engine.url.host,
                        port=engine.url.port
                        or {"postgresql": 5432, "mysql": 3306, "mariadb": 3306}.get(dialect),
                        **checks["database"].model_dump(),
                    ),
                    AdminConnection(
                        id="cache",
                        technology="memory" if in_memory else "redis",
                        host=cache_host,
                        port=cache_port,
                        **checks["redis"].model_dump(),
                    ),
                    AdminConnection(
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
                environment_values=AdminEnvironmentValues(
                    APP_MODE=access.mode,
                    EMAIL_ENABLED=access.email,
                    LOGIN_ENABLED=access.login,
                    OAUTH_ENABLED=access.oauth,
                    STRIPE_ENABLED=access.billing,
                    REDIS_IN_MEMORY=in_memory,
                ),
                environment=AdminEnvironment(
                    app_mode=access.mode,
                    email_enabled=access.email,
                    login_enabled=access.login,
                    oauth_enabled=access.login and access.oauth,
                    oauth_providers=provider_names() if access.login and access.oauth else [],
                    billing_configured=access.billing,
                    billing_enabled=billing.enabled,
                    billing_mode=("live" if billing.livemode else "test")
                    if billing.enabled
                    else "disabled",
                    developer_enabled=access.mode == "development",
                    redis_in_memory=in_memory,
                ),
            )
        except Exception as exc:
            raise AdminException(AdminErrorCode.STATUS_FAILED) from exc


DemoSnapshot = TypeVar("DemoSnapshot")


class AdminDemoSnapshots:
    """Only sanitized data is retained; coalesce public traffic per process."""

    def __init__(self) -> None:
        self.cache: dict[str, tuple[float, object]] = {}
        self.pending: dict[str, asyncio.Task] = {}

    async def get(self, key: str, load: Callable[[], Awaitable[DemoSnapshot]]) -> DemoSnapshot:
        cached = self.cache.get(key)
        if cached and monotonic() - cached[0] < 30:
            return cast(DemoSnapshot, cached[1])
        task = self.pending.get(key)
        if task is None or task.done():

            async def run() -> DemoSnapshot:
                result = await asyncio.wait_for(load(), timeout=7)
                self.cache[key] = (monotonic(), result)
                return result

            task = asyncio.create_task(run())
            self.pending[key] = task
        try:
            return await asyncio.wait_for(asyncio.shield(task), 8)
        except Exception as exc:
            raise AdminException(AdminErrorCode.DEMO_FAILED) from exc

    async def reset(self) -> None:
        tasks = list(self.pending.values())
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        self.pending.clear()
        self.cache.clear()


DEMO_SNAPSHOTS = AdminDemoSnapshots()


def require_demo_enabled() -> None:
    if not access_policy().demo:
        raise AdminException(AdminErrorCode.DEMO_DISABLED)


def _demo_day(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    value = value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
    return value.replace(hour=0, minute=0, second=0, microsecond=0)
