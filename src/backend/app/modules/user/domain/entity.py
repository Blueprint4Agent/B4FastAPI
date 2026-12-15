from dataclasses import dataclass
from datetime import datetime

from .nickname import Nickname
from .policy import UserPolicy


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
    is_active: bool

    def can_verify_email(self) -> bool:
        return UserPolicy.can_verify_email(self.is_active, self.is_verified)

    def confirm_deletion(self, email: str | None) -> None:
        UserPolicy.require_confirmation(self.is_active, self.email, email)

    def ensure_successor(self, other_admin: bool) -> None:
        UserPolicy.require_admin_successor(self.role, other_admin)

    def ensure_active(self) -> None:
        UserPolicy.require_active(self.is_active)

    def ensure_login(self, verification_required: bool) -> None:
        self.ensure_active()
        UserPolicy.require_verified(self.is_verified, verification_required)


@dataclass(frozen=True, slots=True)
class Registration:
    email: str
    name: Nickname
    verification_required: bool

    @property
    def verified(self) -> bool:
        return not self.verification_required

    def __post_init__(self) -> None:
        UserPolicy.validate_registration(self.email)


@dataclass(frozen=True, slots=True)
class OAuthRegistration:
    email: str
    name: Nickname

    @property
    def verified(self) -> bool:
        return True

    def __post_init__(self) -> None:
        UserPolicy.validate_oauth_registration(self.email)
