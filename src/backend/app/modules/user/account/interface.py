from datetime import datetime
from typing import Protocol, TypedDict

from app.common.domain.directory import DirectoryPage


class ProfileChanges(TypedDict, total=False):
    name: str
    bio: str | None
    location: str | None
    keyboard_shortcuts: dict[str, list[str]] | None


class NotificationRecipient(TypedDict):
    email: str
    name: str


class ProfileInfo(NotificationRecipient):
    id: int
    role: str
    created_at: datetime
    is_verified: bool
    profile_image_url: str | None
    keyboard_shortcuts: dict[str, list[str]] | None
    bio: str | None
    location: str | None


class AccountModule(Protocol):
    async def notification_recipient(self, user_id: int) -> NotificationRecipient | None: ...
    async def find_profile(self, user_id: int) -> ProfileInfo | None: ...
    async def profile(self, user_id: int) -> ProfileInfo: ...
    async def update_profile(self, user_id: int, changes: ProfileChanges) -> ProfileInfo: ...
    async def directory(
        self, page: int, page_size: int, search: str, role: str | None, is_active: bool | None
    ) -> DirectoryPage: ...
    async def role_stats(self) -> dict[str, int]: ...
    async def bootstrap(self, email: str, name: str) -> tuple[ProfileInfo, bool]: ...
    def verify_bootstrap(
        self, account: ProfileInfo, owner_id: int | None, has_password: bool
    ) -> None: ...
    async def set_operator_role(
        self, email: str, role: str, operator: str
    ) -> tuple[int, str, str]: ...
