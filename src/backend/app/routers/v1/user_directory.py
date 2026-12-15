from fastapi import APIRouter, Depends, Query

from app.deps import get_current_directory_user
from app.routers.account import UserResponse, UserRole
from app.routers.directory import AdminUserListResponse, UserRoleStatsResponse
from app.routers.list_query import DEFAULT_PAGE_SIZE, PageQuery, PageSizeQuery, SearchQuery
from app.routers.observation import observe_service
from app.routers.openapi import error_responses
from app.usecases.user_directory.list_users import list_users
from app.usecases.user_directory.role_stats import role_stats

router = APIRouter()


@router.get(
    "/admin/user-role-stats",
    response_model=UserRoleStatsResponse,
    responses=error_responses(auth="user"),
)
async def admin_user_role_stats(
    _current_admin_user: UserResponse = Depends(get_current_directory_user),
):
    return await role_stats()


@router.get(
    "/admin/users",
    response_model=AdminUserListResponse,
    responses=error_responses(list_users, auth="user"),
)
@observe_service("auth.admin_users")
async def admin_users(
    _current_admin_user: UserResponse = Depends(get_current_directory_user),
    page: PageQuery = 1,
    page_size: PageSizeQuery = DEFAULT_PAGE_SIZE,
    search: SearchQuery = "",
    role: UserRole | None = Query(default=None),
    is_active: bool | None = Query(default=None),
):
    return await list_users(
        page=page,
        page_size=page_size,
        search=search,
        role=role.value if role else None,
        is_active=is_active,
    )
