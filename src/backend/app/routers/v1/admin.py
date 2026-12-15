from typing import Annotated

from fastapi import APIRouter, Depends, Response

from app.core.observability.service import observe_service
from app.deps import get_current_admin_user
from app.routers.error_contracts import AccountRoute, errors_from
from app.routers.list_query import DEFAULT_PAGE_SIZE, PageQuery, PageSizeQuery, SearchQuery
from app.usecases import admin
from app.usecases.contracts.account import UserResponse, UserRole
from app.usecases.contracts.admin import AdminStatusResponse, AdminUserListResponse

router = APIRouter(route_class=AccountRoute)


@router.get("/status", response_model=AdminStatusResponse)
@errors_from(admin.status)
@observe_service("admin.status")
async def status(
    response: Response,
    current_user: Annotated[UserResponse, Depends(get_current_admin_user)],
) -> AdminStatusResponse:
    response.headers["Cache-Control"] = "no-store"
    return await admin.status()


@router.get(
    "/demo/users",
    response_model=AdminUserListResponse,
    dependencies=[Depends(admin.require_demo_enabled)],
)
@errors_from(admin.demo_users)
@observe_service("admin.demo_users")
async def demo_users(
    response: Response,
    page: PageQuery = 1,
    page_size: PageSizeQuery = DEFAULT_PAGE_SIZE,
    search: SearchQuery = "",
    role: UserRole | None = None,
    is_active: bool | None = None,
) -> AdminUserListResponse:
    response.headers["Cache-Control"] = "no-store"
    return await admin.demo_users(
        page=page, page_size=page_size, search=search, role=role, is_active=is_active
    )


@router.get(
    "/demo/status",
    response_model=AdminStatusResponse,
    dependencies=[Depends(admin.require_demo_enabled)],
)
@errors_from(admin.demo_status)
@observe_service("admin.demo_status")
async def demo_status(
    response: Response,
) -> AdminStatusResponse:
    response.headers["Cache-Control"] = "no-store"
    return await admin.demo_status()
