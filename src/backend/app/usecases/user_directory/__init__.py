from app.bindings.access import accounts
from app.common.usecase import errors
from app.usecases.contracts.user_directory import AdminUserListResponse, UserRoleStatsResponse


async def role_stats() -> UserRoleStatsResponse:
    return UserRoleStatsResponse.model_validate(await accounts.role_stats())


@errors("ADMIN_USERS_FAILED")
async def list_users(
    *, page: int, page_size: int, search: str, role: str | None, is_active: bool | None
) -> AdminUserListResponse:
    return AdminUserListResponse.model_validate(
        await accounts.directory(page, page_size, search, role, is_active)
    )
