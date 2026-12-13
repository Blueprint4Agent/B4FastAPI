from datetime import datetime
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.user.domain.policy import UserPolicy

EMAIL_PATTERN = UserPolicy.EMAIL_PATTERN


class UserRole(StrEnum):
    USER = "user"
    ADMIN = "admin"
    MANAGER = "manager"


ShortcutKey = Annotated[str, Field(min_length=1, max_length=32)]
ShortcutKeys = Annotated[list[ShortcutKey], Field(min_length=1, max_length=5)]


class KeyboardShortcuts(BaseModel):
    model_config = ConfigDict(extra="forbid")

    toggleSidebar: ShortcutKeys
    openSettings: ShortcutKeys
    openProfile: ShortcutKeys | None = None

    @model_validator(mode="after")
    def validate_bindings(self):
        modifiers = {"mod", "ctrl", "meta", "alt", "shift"}
        bindings = [self.toggleSidebar, self.openSettings]
        if self.openProfile is not None:
            bindings.append(self.openProfile)
        for keys in bindings:
            primary = [key for key in keys if key not in modifiers]
            if (
                len(primary) != 1
                or primary[0] in {"dead", "unidentified", "control"}
                or any(key != key.lower() or not key.isprintable() or key.isspace() for key in keys)
                or len(set(keys)) != len(keys)
            ):
                raise ValueError("Invalid shortcut keys.")
        for platform_modifier in ("meta", "ctrl"):
            resolved = [
                [platform_modifier if key == "mod" else key for key in keys] for keys in bindings
            ]
            if any(len(set(keys)) != len(keys) for keys in resolved):
                raise ValueError("Duplicate shortcut modifier.")
            if len({frozenset(keys) for keys in resolved}) != len(resolved):
                raise ValueError("Shortcut bindings must be distinct on every platform.")
        return self


class UserResponse(BaseModel):
    bio: str | None = None
    location: str | None = None
    has_password: bool = False
    id: int
    email: str
    name: str
    role: UserRole
    profile_image_url: str | None = None
    keyboard_shortcuts: KeyboardShortcuts | None = None
    oauth_providers: list[str] = Field(default_factory=list)
    is_verified: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ResetPasswordResponse(BaseModel):
    message: str
