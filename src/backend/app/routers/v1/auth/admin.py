from fastapi import APIRouter, Query

from app.http.dependencies.authentication import DirectoryUser
from app.http.dependencies.query import DEFAULT_PAGE_SIZE, PageQuery, PageSizeQuery, SearchQuery
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.responses import AdminUserListResponse, UserRoleStatsResponse
from app.routers.common.types import UserRole
from app.usecases.user_directory.list_users import Input as ListUsersInput, ListUsers
from app.usecases.user_directory.role_stats import GetRoleStats, Input as GetRoleStatsInput

router = APIRouter()


@router.get(
    "/admin/user-role-stats",
    response_model=UserRoleStatsResponse,
)
@inject
async def admin_user_role_stats(
    _current_admin_user: DirectoryUser, *, operation: GetRoleStats
) -> UserRoleStatsResponse:
    output = await operation.execute(GetRoleStatsInput())
    return UserRoleStatsResponse.model_validate(output.stats)


@router.get(
    "/admin/users",
    response_model=AdminUserListResponse,
    responses=error_responses("ADMIN_USERS_FAILED"),
)
@inject
async def admin_users(
    _current_admin_user: DirectoryUser,
    page: PageQuery = 1,
    page_size: PageSizeQuery = DEFAULT_PAGE_SIZE,
    search: SearchQuery = "",
    role: UserRole | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    *,
    operation: ListUsers,
) -> AdminUserListResponse:
    output = await operation.execute(
        ListUsersInput(
            page=page,
            page_size=page_size,
            search=search,
            role=role.value if role else None,
            is_active=is_active,
        )
    )
    return AdminUserListResponse.model_validate(output.result)
