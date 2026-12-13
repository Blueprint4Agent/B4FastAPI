from fastapi import APIRouter, Depends, Query

from app.core.observability.service import observe_service
from app.deps import get_current_directory_user
from app.routers.error_contracts import AccountRoute, errors_from
from app.routers.list_query import DEFAULT_PAGE_SIZE, PageQuery, PageSizeQuery, SearchQuery
from app.usecases import user_directory
from app.usecases.contracts.account import UserResponse, UserRole
from app.usecases.contracts.user_directory import AdminUserListResponse, UserRoleStatsResponse

router = APIRouter(route_class=AccountRoute)


@router.get(
    "/admin/user-role-stats",
    response_model=UserRoleStatsResponse,
)
async def admin_user_role_stats(
    _current_admin_user: UserResponse = Depends(get_current_directory_user),
) -> UserRoleStatsResponse:
    return await user_directory.role_stats()


@router.get(
    "/admin/users",
    response_model=AdminUserListResponse,
)
@errors_from(user_directory.list_users)
@observe_service("auth.admin_users")
async def admin_users(
    _current_admin_user: UserResponse = Depends(get_current_directory_user),
    page: PageQuery = 1,
    page_size: PageSizeQuery = DEFAULT_PAGE_SIZE,
    search: SearchQuery = "",
    role: UserRole | None = Query(default=None),
    is_active: bool | None = Query(default=None),
) -> AdminUserListResponse:
    return await user_directory.list_users(
        page=page,
        page_size=page_size,
        search=search,
        role=role.value if role else None,
        is_active=is_active,
    )
