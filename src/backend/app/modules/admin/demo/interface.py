from collections.abc import Awaitable, Callable
from typing import Protocol

from app.common.domain.directory import AccountSummary, DirectoryPage, DirectoryUser, LoginRecord
from app.modules.admin.common.interface import AdminStatus


class DemoModule(Protocol):
    def require_demo(self) -> None: ...
    async def demo_status(self, load: Callable[[], Awaitable[AdminStatus]]) -> AdminStatus: ...
    def mask_users(
        self, accounts: list[AccountSummary], logins: list[LoginRecord]
    ) -> list[DirectoryUser]: ...
    async def demo_users(
        self,
        load: Callable[[], Awaitable[list[DirectoryUser]]],
        *,
        page: int,
        page_size: int,
        search: str,
        role: str | None,
        is_active: bool | None,
    ) -> DirectoryPage: ...
    async def reset(self) -> None: ...
