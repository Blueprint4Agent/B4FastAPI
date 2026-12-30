from datetime import datetime
from typing import TypedDict


class AccountSummary(TypedDict):
    id: int
    role: str
    is_active: bool
    is_verified: bool
    created_at: datetime


class LoginRecord(TypedDict):
    user_id: int
    provider: str
    last_login_at: datetime | None


class DirectoryUser(AccountSummary):
    email: str
    name: str
    last_login_at: datetime | None
    login_providers: list[str]


class DirectoryPage(TypedDict):
    items: list[DirectoryUser]
    page: int
    page_size: int
    total: int
    summary: dict[str, int]
