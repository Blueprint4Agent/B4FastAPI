from collections.abc import Awaitable, Callable
from copy import deepcopy

from app.common.domain.directory import AccountSummary, DirectoryPage, DirectoryUser, LoginRecord
from app.common.health import StatusProbe
from app.modules.admin.domain.policy import DemoPolicy, StatusReport
from app.modules.admin.domain.ports import DemoCache, DemoEnabled, UserAlias
from app.modules.admin.exceptions import StatusFailed
from app.modules.admin.interface import AdminModule, AdminStatus


class AdminModuleImpl(AdminModule):
    def __init__(
        self,
        probe: StatusProbe,
        cache: DemoCache,
        alias: UserAlias,
        demo_enabled: DemoEnabled,
        policy: StatusReport,
    ):
        self._probe = probe
        self._cache = cache
        self._alias = alias
        self._demo_enabled = demo_enabled
        self._policy = policy

    def require_demo(self) -> None:
        DemoPolicy.require_enabled(self._demo_enabled())

    async def status(
        self, *, enabled: bool, live: bool, billing_probe: Callable[[], Awaitable[None]]
    ) -> AdminStatus:
        try:
            observed = await self._probe.read(
                email_enabled=self._policy.email,
                billing_enabled=enabled,
                billing_probe=billing_probe,
            )
            return self._policy.report(observed, enabled=enabled, live=live)
        except Exception:
            raise StatusFailed() from None

    async def demo_status(self, load: Callable[[], Awaitable[AdminStatus]]) -> AdminStatus:
        self.require_demo()

        async def public_status() -> AdminStatus:
            return DemoPolicy.public_status(await load())

        result = await self._cache.get("status", public_status)
        self.require_demo()
        return deepcopy(result)

    def mask_users(
        self, accounts: list[AccountSummary], logins: list[LoginRecord]
    ) -> list[DirectoryUser]:
        return DemoPolicy.mask(accounts, logins, self._alias)

    async def demo_users(
        self,
        load: Callable[[], Awaitable[list[DirectoryUser]]],
        *,
        page: int,
        page_size: int,
        search: str,
        role: str | None,
        is_active: bool | None,
    ) -> DirectoryPage:
        self.require_demo()
        items = await self._cache.get("users", load)
        self.require_demo()
        return DemoPolicy.page(items, page, page_size, search, role, is_active)

    async def reset(self) -> None:
        await self._cache.reset()
