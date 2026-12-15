from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from app.common.exceptions import operation_failure
from app.common.transaction import Transactions
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.injection import inject
from app.modules.admin.exceptions import DemoFailed
from app.modules.admin.interface import AdminModule

from .load_demo_users import Input as LoadInput, LoadDemoUsers


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    page: int
    page_size: int
    search: str
    role: str | None
    is_active: bool | None
    load: Callable[[], Awaitable[list[dict]]]


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: dict


class ListDemoUsers(BaseUseCase[Input, Output]):
    def __init__(self, admin: AdminModule):
        self._admin = admin

    async def execute(self, data: Input) -> Output:
        return Output(
            await self._admin.demo_users(
                data.load,
                page=data.page,
                page_size=data.page_size,
                search=data.search,
                role=data.role,
                is_active=data.is_active,
            )
        )


@errors("ADMIN_DEMO_DISABLED", "ADMIN_DEMO_FAILED")
@operation_failure(DemoFailed)
@inject
async def demo_users(
    *,
    page: int,
    page_size: int,
    search: str,
    role: str | None,
    is_active: bool | None,
    operation: LoadDemoUsers,
    transactions: Transactions,
    listing: ListDemoUsers,
) -> dict:

    async def load() -> list[dict]:
        result = await transactions.execute(operation, LoadInput())
        return result.result

    data = Input(page, page_size, search, role, is_active, load)
    output = await listing.execute(data)
    return output.result
