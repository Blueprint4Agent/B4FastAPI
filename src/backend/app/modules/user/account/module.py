from app.common.domain.directory import DirectoryPage
from app.modules.user.account.exceptions import ProfileUpdateFailed
from app.modules.user.common.domain.nickname import Nickname
from app.modules.user.common.exceptions import UserNotFound

from .domain.keyboard_shortcuts import KeyboardShortcuts
from .domain.region_code import RegionCode
from .interface import AccountModule, NotificationRecipient, ProfileChanges, ProfileInfo
from .repository import AccountRepository


class AccountModuleImpl(AccountModule):
    def __init__(self, repository: AccountRepository):
        self._repository = repository

    async def notification_recipient(self, user_id: int) -> NotificationRecipient | None:
        return await self._repository.notification_recipient(user_id)

    async def find_profile(self, user_id: int) -> ProfileInfo | None:
        return await self._repository.profile(user_id)

    async def profile(self, user_id: int) -> ProfileInfo:
        user = await self._repository.profile(user_id)
        if user is None:
            raise UserNotFound()
        return user

    async def update_profile(self, user_id: int, changes: ProfileChanges) -> ProfileInfo:
        changes = changes.copy()
        if "name" in changes:
            changes["name"] = Nickname(changes["name"]).value
        if "location" in changes:
            region = RegionCode.optional(changes["location"])
            changes["location"] = region.value if region else None
        if changes.get("keyboard_shortcuts") is not None:
            changes["keyboard_shortcuts"] = KeyboardShortcuts(
                changes["keyboard_shortcuts"]
            ).as_dict()
        user = await self._repository.update_profile(user_id, changes)
        if user is None:
            raise ProfileUpdateFailed()
        return user

    async def directory(
        self, page: int, page_size: int, search: str, role: str | None, is_active: bool | None
    ) -> DirectoryPage:
        return await self._repository.directory(page, page_size, search.strip(), role, is_active)

    async def role_stats(self) -> dict[str, int]:
        return await self._repository.role_stats()

    async def bootstrap(self, email: str, name: str) -> tuple[ProfileInfo, bool]:
        if not email or not name:
            raise ValueError("Bootstrap email and name are required.")
        account, created = await self._repository.reserve_bootstrap(email, name)
        if not account or account["role"] != "admin":
            raise ValueError(
                "Bootstrap identity conflict: use a dedicated active development admin account."
            )
        return account, created

    def verify_bootstrap(
        self, account: ProfileInfo, owner_id: int | None, has_password: bool
    ) -> None:
        if owner_id != account["id"] or has_password:
            raise ValueError(
                "Bootstrap identity conflict: use a dedicated active development admin account."
            )

    async def set_operator_role(self, email: str, role: str, operator: str) -> tuple[int, str, str]:
        if role not in ("admin", "manager", "user"):
            raise ValueError("Unsupported account role.")
        return await self._repository.set_operator_role(
            email.strip().lower(), role, operator=operator
        )
