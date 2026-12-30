from datetime import datetime
from typing import TypedDict


class UserDirectoryItem(TypedDict):
    id: int
    email: str
    name: str
    role: str
    is_active: bool
    is_verified: bool
    created_at: datetime
    login_providers: list[str]
    last_login_at: datetime | None


class UserDirectoryPage(TypedDict):
    items: list[UserDirectoryItem]
    total: int
    page: int
    page_size: int
    summary: dict[str, int]
