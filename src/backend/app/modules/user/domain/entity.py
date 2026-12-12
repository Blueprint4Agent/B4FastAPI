from dataclasses import dataclass
from datetime import datetime

from ..exceptions import EmailNotVerified


@dataclass(frozen=True, slots=True)
class User:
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

    def ensure_login(self, verification_required: bool) -> None:
        if verification_required and not self.is_verified:
            raise EmailNotVerified()
