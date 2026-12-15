from dataclasses import dataclass

from app.common.exceptions import operation_failure
from app.common.transaction import Transactions, transactional
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.injection import inject
from app.modules.identity.interface import IdentityModule
from app.modules.user.exceptions import DirectoryFailed
from app.modules.user.interface import AccountModule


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


class ListUsers(BaseUseCase[Input, Output]):
    def __init__(self, accounts: AccountModule, identities: IdentityModule):
        self._accounts = accounts
        self._identities = identities

    @transactional
    async def execute(self, data: Input) -> Output:
        page = await self._accounts.directory(
            data.page, data.page_size, data.search, data.role, data.is_active
        )
        details = await self._identities.login_summary(tuple(item["id"] for item in page["items"]))
        for item in page["items"]:
            item.update(details[item["id"]])
        return Output(page)


@errors("ADMIN_USERS_FAILED")
@operation_failure(DirectoryFailed)
@inject
async def list_users(
    *,
    page: int,
    page_size: int,
    search: str,
    role: str | None,
    is_active: bool | None,
    operation: ListUsers,
    transactions: Transactions,
) -> dict:
    data = Input(page, page_size, search, role, is_active)
    output = await transactions.execute(operation, data)
    return output.result
