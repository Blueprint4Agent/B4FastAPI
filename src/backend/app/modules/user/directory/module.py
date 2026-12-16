from app.common.domain.directory import AccountSummary, DirectoryPage

from .interface import DirectoryModule, NotificationRecipient
from .repository import DirectoryRepository


class DirectoryModuleImpl(DirectoryModule):
    def __init__(self, repository: DirectoryRepository):
        self._repository = repository

    async def demo_accounts(self) -> list[AccountSummary]:
        return await self._repository.demo_accounts()

    async def contacts(self, user_ids: tuple[int, ...]) -> dict[int, tuple[str, str]]:
        return await self._repository.contacts(user_ids)

    async def active_admin_ids(self) -> tuple[int, ...]:
        return await self._repository.active_admin_ids()

    async def notification_recipient(self, user_id: int) -> NotificationRecipient | None:
        return await self._repository.notification_recipient(user_id)

    async def directory(
        self, page: int, page_size: int, search: str, role: str | None, is_active: bool | None
    ) -> DirectoryPage:
        return await self._repository.directory(page, page_size, search.strip(), role, is_active)

    async def role_stats(self) -> dict[str, int]:
        return await self._repository.role_stats()

    async def set_operator_role(self, email: str, role: str, operator: str) -> tuple[int, str, str]:
        if role not in ("admin", "manager", "user"):
            raise ValueError("Unsupported account role.")
        return await self._repository.set_operator_role(
            email.strip().lower(), role, operator=operator
        )
