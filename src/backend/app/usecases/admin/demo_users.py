from dataclasses import dataclass

from app.common.domain.directory import DirectoryPage, DirectoryUser
from app.common.exceptions import operation_failure
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.admin.demo.exceptions import DemoFailed
from app.modules.admin.demo.interface import DemoModule

from .load_demo_users import Input as LoadInput, LoadDemoUsers


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    page: int
    page_size: int
    search: str
    role: str | None
    is_active: bool | None


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: DirectoryPage


class ListDemoUsers(BaseUseCase[Input, Output]):
    def __init__(self, demo: DemoModule, users: LoadDemoUsers):
        self._demo = demo
        self._users = users

    async def _load(self) -> list[DirectoryUser]:
        output = await self._users.execute(LoadInput())
        return output.result

    @operation_failure(DemoFailed)
    async def execute(self, data: Input) -> Output:
        return Output(
            await self._demo.demo_users(
                self._load,
                page=data.page,
                page_size=data.page_size,
                search=data.search,
                role=data.role,
                is_active=data.is_active,
            )
        )
