from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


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

    async def create(self, email: str, name: str, *, verification_required: bool) -> UserInfo: ...

    async def get_by_id(self, user_id: int) -> UserInfo: ...
    async def login(
        self, user_id: int | None, *, verification_required: bool
    ) -> UserInfo | None: ...

    async def verification_recipient(self, user_id: int | None) -> UserInfo | None: ...
    async def reset_recipient(self, user_id: int | None) -> UserInfo | None: ...
    async def verify_email(self, user_id: int) -> UserInfo: ...
    async def recovery_account(self, user_id: int) -> UserInfo: ...
    async def deletion_recipient(self, user_id: int, email: str | None = None) -> UserInfo: ...
    async def prepare_deletion(
        self, user_id: int, email: str
    ) -> Callable[[], Awaitable[dict | None]]: ...
    async def oauth_account(
        self, linked_id: int | None, email: str, name: str
    ) -> tuple[UserInfo, bool]: ...
