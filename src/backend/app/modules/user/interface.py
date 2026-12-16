from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol, TypedDict

from app.common.domain.directory import AccountSummary, DirectoryPage
from app.common.domain.email import Email
from app.common.domain.photo import PhotoReference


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


@dataclass(frozen=True, slots=True)
class UserInfo:
    id: int
    email: str
    name: str
    role: str
    created_at: datetime
    is_verified: bool
    profile_image_url: str | None
    keyboard_shortcuts: dict[str, list[str]] | None
    bio: str | None
    location: str | None


class UserModule(Protocol):
    """Expose account information without exporting domain entities."""

    async def demo_accounts(self) -> list[AccountSummary]: ...

    async def contacts(self, user_ids: tuple[int, ...]) -> dict[int, tuple[str, str]]: ...

    async def active_admin_ids(self) -> tuple[int, ...]: ...

    async def create(self, email: Email, name: str, *, verification_required: bool) -> UserInfo: ...

    async def get_by_id(self, user_id: int) -> UserInfo: ...
    async def login(
        self, user_id: int | None, *, verification_required: bool
    ) -> UserInfo | None: ...

    async def verification_recipient(self, user_id: int | None) -> UserInfo | None: ...
    async def reset_recipient(self, user_id: int | None) -> UserInfo | None: ...
    async def verify_email(self, user_id: int) -> UserInfo: ...
    async def active_account(self, user_id: int) -> UserInfo: ...
    async def deletion_recipient(self, user_id: int, email: Email | None = None) -> UserInfo: ...
    async def prepare_deletion(
        self, user_id: int, email: Email
    ) -> Callable[[], Awaitable[PhotoReference | None]]: ...
    async def oauth_account(
        self, linked_id: int | None, email: str, name: str
    ) -> tuple[UserInfo, bool]: ...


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


class UserChangeModule(UserModule, Protocol):
    """Account operations requiring serialization against concurrent changes."""
