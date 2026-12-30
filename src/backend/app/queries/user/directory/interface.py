from typing import Protocol

from app.common.exceptions import DomainError

from .model import UserDirectoryPage


class UserDirectoryQueryFailed(DomainError):
    code = "ADMIN_USERS_FAILED"


class UserDirectoryQueryRepository(Protocol):
    async def list_users(
        self, *, page: int, page_size: int, search: str, role: str | None, is_active: bool | None
    ) -> UserDirectoryPage: ...
