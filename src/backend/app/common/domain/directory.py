from datetime import datetime
from typing import NotRequired, TypedDict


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


class LoginSummary(TypedDict):
    login_providers: list[str]
    last_login_at: datetime | None


class DirectoryUser(AccountSummary):
    email: str
    name: str
    last_login_at: NotRequired[datetime | None]
    login_providers: NotRequired[list[str]]


class DirectoryPage(TypedDict):
    items: list[DirectoryUser]
    page: int
    page_size: int
    total: int
    summary: dict[str, int]
