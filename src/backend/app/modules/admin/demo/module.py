from collections.abc import Awaitable, Callable
from copy import deepcopy

from app.common.domain.directory import AccountSummary, DirectoryPage, DirectoryUser, LoginRecord
from app.modules.admin.common.interface import AdminStatus

from .domain.policy import DemoPolicy
from .domain.ports import DemoCache, DemoEnabled, UserAlias
from .interface import DemoModule


class DemoModuleImpl(DemoModule):
    def __init__(self, cache: DemoCache, alias: UserAlias, demo_enabled: DemoEnabled):
        self._cache = cache
        self._alias = alias
        self._demo_enabled = demo_enabled

    def require_demo(self) -> None:
        DemoPolicy.require_enabled(self._demo_enabled())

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
