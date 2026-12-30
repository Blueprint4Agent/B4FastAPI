from dataclasses import dataclass

from app.common.exceptions import operation_failure
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.injection import transactional
from app.queries.user.directory.interface import (
    UserDirectoryQueryFailed,
    UserDirectoryQueryRepository,
)
from app.queries.user.directory.model import UserDirectoryPage


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    page: int
    page_size: int
    search: str
    role: str | None
    is_active: bool | None


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: UserDirectoryPage


class ListUsers(BaseUseCase[Input, Output]):
    def __init__(self, users: UserDirectoryQueryRepository):
        self._users = users

    @operation_failure(UserDirectoryQueryFailed)
    @transactional
    async def execute(self, data: Input) -> Output:
        page = await self._users.list_users(
            page=data.page,
            page_size=data.page_size,
            search=data.search.strip(),
            role=data.role,
            is_active=data.is_active,
        )
        return Output(page)
