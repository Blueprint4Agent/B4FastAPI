from fastapi import APIRouter, Depends, Response

from app.http.dependencies.query import DEFAULT_PAGE_SIZE, PageQuery, PageSizeQuery, SearchQuery
from app.http.observation import observe_service
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.responses import AdminUserListResponse
from app.routers.common.types import UserRole
from app.routers.v1.admin.responses import AdminStatusResponse
from app.usecases.admin.demo_access import require_demo_enabled
from app.usecases.admin.demo_status import GetDemoStatus, Input as GetDemoStatusInput
from app.usecases.admin.demo_users import Input as ListDemoUsersInput, ListDemoUsers

DEMO_ERRORS = ("ADMIN_DEMO_DISABLED", "ADMIN_DEMO_FAILED")

router = APIRouter()


@router.get(
    "/demo/users",
    response_model=AdminUserListResponse,
    dependencies=[Depends(require_demo_enabled)],
    responses=error_responses(*DEMO_ERRORS),
)
@observe_service("admin.demo_users")
@inject
async def demo_users(
    response: Response,
    page: PageQuery = 1,
    page_size: PageSizeQuery = DEFAULT_PAGE_SIZE,
    search: SearchQuery = "",
    role: UserRole | None = None,
    is_active: bool | None = None,
    *,
    operation: ListDemoUsers,
):
    response.headers["Cache-Control"] = "no-store"
    return (
        await operation.execute(
            ListDemoUsersInput(
                page=page,
                page_size=page_size,
                search=search,
                role=role.value if role else None,
                is_active=is_active,
            )
        )
    ).result


@router.get(
    "/demo/status",
    response_model=AdminStatusResponse,
    dependencies=[Depends(require_demo_enabled)],
    responses=error_responses(*DEMO_ERRORS),
)
@observe_service("admin.demo_status")
@inject
async def demo_status(response: Response, *, operation: GetDemoStatus):
    response.headers["Cache-Control"] = "no-store"
    return (await operation.execute(GetDemoStatusInput())).result
