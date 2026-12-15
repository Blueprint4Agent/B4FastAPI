from app.bindings.access import identities, users
from app.bindings.admin import admin_module
from app.bindings.billing import billing
from app.common.providers.database import transactions
from app.common.usecase import errors
from app.core.error.failures import operation_failure
from app.modules.admin.exceptions import DemoFailed, StatusFailed
from app.usecases.contracts.admin import AdminStatusResponse, AdminUserListResponse
from app.usecases.integration_health import check_billing_connection

from .demo_status import GetDemoStatus, Input as DemoStatusInput
from .demo_users import Input as DemoUsersInput, ListDemoUsers
from .load_demo_users import Input as LoadInput, LoadDemoUsers
from .status import GetStatus, Input as StatusInput


async def reset_demo_cache() -> None:
    await admin_module().reset()


@errors("ADMIN_DEMO_DISABLED")
async def require_demo_enabled() -> None:
    admin_module().require_demo()


async def _read_status() -> dict:
    result = await GetStatus(admin_module(), billing, check_billing_connection).execute(
        StatusInput()
    )
    return result.result


@errors("INSUFFICIENT_ROLE", "ADMIN_STATUS_FAILED")
@operation_failure(StatusFailed)
async def status() -> AdminStatusResponse:
    return AdminStatusResponse.model_validate(await _read_status())


@errors("ADMIN_DEMO_DISABLED", "ADMIN_DEMO_FAILED")
@operation_failure(DemoFailed)
async def demo_status() -> AdminStatusResponse:
    output = await GetDemoStatus(admin_module(), _read_status).execute(DemoStatusInput())
    return AdminStatusResponse.model_validate(output.result)


@errors("ADMIN_DEMO_DISABLED", "ADMIN_DEMO_FAILED")
@operation_failure(DemoFailed)
async def demo_users(
    *, page: int, page_size: int, search: str, role: str | None, is_active: bool | None
) -> AdminUserListResponse:
    admin = admin_module()

    async def load() -> list[dict]:
        result = await transactions.execute(LoadDemoUsers(admin, users, identities), LoadInput())
        return result.result

    data = DemoUsersInput(page, page_size, search, role, is_active)
    output = await ListDemoUsers(admin, load).execute(data)
    return AdminUserListResponse.model_validate(output.result)
