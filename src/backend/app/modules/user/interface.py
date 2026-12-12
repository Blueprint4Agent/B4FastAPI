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
