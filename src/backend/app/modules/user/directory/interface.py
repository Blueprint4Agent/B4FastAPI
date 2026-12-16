from typing import Protocol, TypedDict

from app.common.domain.directory import AccountSummary, DirectoryPage


class NotificationRecipient(TypedDict):
    email: str
    name: str


class DirectoryModule(Protocol):
    async def demo_accounts(self) -> list[AccountSummary]: ...

    async def contacts(self, user_ids: tuple[int, ...]) -> dict[int, tuple[str, str]]: ...

    async def active_admin_ids(self) -> tuple[int, ...]: ...

    async def notification_recipient(self, user_id: int) -> NotificationRecipient | None: ...

    async def directory(
        self, page: int, page_size: int, search: str, role: str | None, is_active: bool | None
    ) -> DirectoryPage: ...

    async def role_stats(self) -> dict[str, int]: ...

    async def set_operator_role(
        self, email: str, role: str, operator: str
    ) -> tuple[int, str, str]: ...
