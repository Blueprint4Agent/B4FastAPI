from app.common.transaction import Transactions
from app.common.usecase import errors
from app.core.error.failures import operation_failure
from app.injection import inject
from app.modules.user.exceptions import DirectoryFailed
from app.modules.user.interface import AccountModule
from app.usecases.contracts.user_directory import AdminUserListResponse, UserRoleStatsResponse

from .list_users import Input, ListUsers


@inject
async def role_stats(*, accounts: AccountModule) -> UserRoleStatsResponse:
    return UserRoleStatsResponse.model_validate(await accounts.role_stats())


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
) -> AdminUserListResponse:
    data = Input(page, page_size, search, role, is_active)
    output = await transactions.execute(operation, data)
    return AdminUserListResponse.model_validate(output.result)


@inject
async def set_operator_role(
    email: str, role: str, operator: str, *, accounts: AccountModule
) -> tuple[int, str, str]:
    return await accounts.set_operator_role(email, role, operator)
