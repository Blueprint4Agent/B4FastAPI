from dataclasses import dataclass
from datetime import datetime

from app.common.usecase import BaseOutput
from app.modules.user.account.interface import UserInfo


@dataclass(frozen=True, slots=True)
class Principal(BaseOutput):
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
    has_password: bool
    oauth_providers: tuple[str, ...]

    @classmethod
    def from_user(
        cls, user: UserInfo, *, has_password: bool, oauth_providers: tuple[str, ...]
    ) -> "Principal":
        return cls(
            id=user.id,
            email=user.email,
            name=user.name,
            role=user.role,
            created_at=user.created_at,
            is_verified=user.is_verified,
            profile_image_url=user.profile_image_url,
            keyboard_shortcuts=user.keyboard_shortcuts,
            bio=user.bio,
            location=user.location,
            has_password=has_password,
            oauth_providers=oauth_providers,
        )
