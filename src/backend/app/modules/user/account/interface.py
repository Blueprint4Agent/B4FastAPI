from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from app.common.domain.email import Email
from app.common.domain.photo import PhotoReference


@dataclass(frozen=True, slots=True, repr=False)
class MailRecipient:
    user_id: int
    email: str
    name: str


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

    def mail_recipient(self) -> MailRecipient:
        return MailRecipient(user_id=self.id, email=self.email, name=self.name)


class AccountModule(Protocol):
    """Expose account information without exporting domain entities."""

    async def bootstrap(self, email: str, name: str) -> tuple[UserInfo, bool]: ...

    def verify_bootstrap(
        self, account: UserInfo, owner_id: int | None, has_password: bool
    ) -> None: ...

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


class AccountChangeModule(AccountModule, Protocol):
    """Account operations requiring serialization against concurrent changes."""
