from app.common.transaction import Transactions
from app.common.usecase import errors
from app.core.error.failures import operation_failure
from app.injection import inject
from app.modules.admin.exceptions import DemoFailed, StatusFailed
from app.modules.admin.interface import AdminModule
from app.usecases.contracts.admin import AdminStatusResponse, AdminUserListResponse
from app.usecases.integration_health import check_billing_connection

from .demo_status import GetDemoStatus, Input as DemoStatusInput
from .demo_users import Input as DemoUsersInput, ListDemoUsers
from .load_demo_users import Input as LoadInput, LoadDemoUsers
from .status import GetStatus, Input as StatusInput


@inject
async def reset_demo_cache(*, admin: AdminModule) -> None:
    await admin.reset()


@errors("ADMIN_DEMO_DISABLED")
@inject
async def require_demo_enabled(*, admin: AdminModule) -> None:
    admin.require_demo()


@inject
async def _read_status(*, operation: GetStatus) -> dict:
    result = await operation.execute(StatusInput(check_billing_connection))
    return result.result


@errors("INSUFFICIENT_ROLE", "ADMIN_STATUS_FAILED")
@operation_failure(StatusFailed)
async def status() -> AdminStatusResponse:
    return AdminStatusResponse.model_validate(await _read_status())


@errors("ADMIN_DEMO_DISABLED", "ADMIN_DEMO_FAILED")
@operation_failure(DemoFailed)
@inject
async def demo_status(*, operation: GetDemoStatus) -> AdminStatusResponse:
    output = await operation.execute(DemoStatusInput(_read_status))
    return AdminStatusResponse.model_validate(output.result)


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
) -> AdminUserListResponse:

    async def load() -> list[dict]:
        result = await transactions.execute(operation, LoadInput())
        return result.result

    data = DemoUsersInput(page, page_size, search, role, is_active, load)
    output = await listing.execute(data)
    return AdminUserListResponse.model_validate(output.result)
