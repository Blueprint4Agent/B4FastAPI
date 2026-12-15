from collections.abc import Awaitable, Callable
from typing import Protocol


class AdminModule(Protocol):
    def require_demo(self) -> None: ...
    async def status(
        self, *, enabled: bool, live: bool, billing_probe: Callable[[], Awaitable[None]]
    ) -> dict: ...
    async def demo_status(self, load: Callable[[], Awaitable[dict]]) -> dict: ...
    def mask_users(self, accounts: list[dict], logins: list[dict]) -> list[dict]: ...
    async def demo_users(
        self,
        load: Callable[[], Awaitable[list[dict]]],
        *,
        page: int,
        page_size: int,
        search: str,
        role: str | None,
        is_active: bool | None,
    ) -> dict: ...
    async def reset(self) -> None: ...
