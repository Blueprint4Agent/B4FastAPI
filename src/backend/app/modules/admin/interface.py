from collections.abc import Awaitable, Callable
from datetime import datetime
from typing import Protocol, TypedDict

from app.common.domain.directory import AccountSummary, DirectoryPage, DirectoryUser, LoginRecord


class AdminStatus(TypedDict):
    status: str
    checked_at: datetime
    connections: list[dict[str, object]]
    startup_checks: dict[str, dict[str, object]]
    integration_checks: dict[str, dict[str, object]]
    environment_values: dict[str, str | bool]
    environment: dict[str, str | bool | list[str]]


class AdminModule(Protocol):
    def require_demo(self) -> None: ...
    async def status(
        self, *, enabled: bool, live: bool, billing_probe: Callable[[], Awaitable[None]]
    ) -> AdminStatus: ...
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
