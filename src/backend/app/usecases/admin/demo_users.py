from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.admin.interface import AdminModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    page: int
    page_size: int
    search: str
    role: str | None
    is_active: bool | None


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: dict


class ListDemoUsers(BaseUseCase[Input, Output]):
    def __init__(self, admin: AdminModule, load: Callable[[], Awaitable[list[dict]]]):
        self._admin = admin
        self._load = load

    async def execute(self, data: Input) -> Output:
        return Output(
            await self._admin.demo_users(
                self._load,
                page=data.page,
                page_size=data.page_size,
                search=data.search,
                role=data.role,
                is_active=data.is_active,
            )
        )
