from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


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
