from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


class UserRole(StrEnum):
    USER = "user"
    ADMIN = "admin"
    MANAGER = "manager"


ShortcutKey = Annotated[str, Field(json_schema_extra={"minLength": 1, "maxLength": 32})]
ShortcutKeys = Annotated[list[ShortcutKey], Field(json_schema_extra={"minItems": 1, "maxItems": 5})]


class KeyboardShortcuts(BaseModel):
    model_config = ConfigDict(extra="forbid")

    toggleSidebar: ShortcutKeys
    openSettings: ShortcutKeys
    openProfile: ShortcutKeys | None = None
