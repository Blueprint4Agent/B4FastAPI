from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel

from app.deps import get_current_admin_user
from app.routers.account import UserResponse, UserRole
from app.routers.directory import AdminUserListResponse as AdminUserListResponse
from app.routers.list_query import DEFAULT_PAGE_SIZE, PageQuery, PageSizeQuery, SearchQuery
from app.routers.observation import observe_service
from app.routers.openapi import error_responses
from app.usecases.admin.demo_access import require_demo_enabled
from app.usecases.admin.demo_status import demo_status as demo_status_action
from app.usecases.admin.demo_users import demo_users as demo_users_action
from app.usecases.admin.status import status as status_action


class StartupCheck(BaseModel):
    status: Literal["ok", "configured", "disabled", "unverified"]
    checked_at: datetime | None = None


class IntegrationCheck(BaseModel):
    status: Literal["ok", "failed", "timeout", "disabled"]
    latency_ms: float | None = None
    checked_at: datetime


class AdminConnection(BaseModel):
    id: Literal["server", "database", "cache", "object_storage"]
    technology: Literal[
        "fastapi",
        "sqlite",
        "postgresql",
        "mysql",
        "mariadb",
        "database",
        "redis",
        "memory",
        "local",
        "s3",
        "r2",
        "supabase",
    ]
    status: Literal["ok", "failed", "timeout"]
    latency_ms: float | None = None
    host: str | None = None
    port: int | None = None
    transport: Literal["filesystem", "https", "http"] | None = None
    probe: Literal["local_io", "bucket_access"] | None = None
    checked_at: datetime | None = None


class AdminEnvironmentValues(BaseModel):
    APP_MODE: Literal["development", "production"]
    EMAIL_ENABLED: bool
    LOGIN_ENABLED: bool
    OAUTH_ENABLED: bool
    STRIPE_ENABLED: bool
    REDIS_IN_MEMORY: bool


class AdminEnvironment(BaseModel):
    app_mode: Literal["development", "production"]
    email_enabled: bool
    login_enabled: bool
    oauth_enabled: bool
    oauth_providers: list[str]
    billing_configured: bool
    billing_enabled: bool
    billing_mode: Literal["disabled", "test", "live"]
    admin_access: Literal["admin_only"] = "admin_only"
    developer_enabled: bool
    redis_in_memory: bool


class AdminStatusResponse(BaseModel):
    status: Literal["ok", "degraded"]
    checked_at: datetime
    connections: list[AdminConnection]
    environment: AdminEnvironment
    environment_values: AdminEnvironmentValues
    startup_checks: dict[str, StartupCheck]
    integration_checks: dict[str, IntegrationCheck]


router = APIRouter()


@router.get(
    "/status",
    response_model=AdminStatusResponse,
    responses=error_responses(status_action, auth="user"),
)
@observe_service("admin.status")
async def status(
    response: Response,
    current_user: Annotated[UserResponse, Depends(get_current_admin_user)],
):
    response.headers["Cache-Control"] = "no-store"
    return await status_action()


@router.get(
    "/demo/users",
    response_model=AdminUserListResponse,
    dependencies=[Depends(require_demo_enabled)],
    responses=error_responses(demo_users_action),
)
@observe_service("admin.demo_users")
async def demo_users(
    response: Response,
    page: PageQuery = 1,
    page_size: PageSizeQuery = DEFAULT_PAGE_SIZE,
    search: SearchQuery = "",
    role: UserRole | None = None,
    is_active: bool | None = None,
):
    response.headers["Cache-Control"] = "no-store"
    return await demo_users_action(
        page=page,
        page_size=page_size,
        search=search,
        role=role.value if role else None,
        is_active=is_active,
    )


@router.get(
    "/demo/status",
    response_model=AdminStatusResponse,
    dependencies=[Depends(require_demo_enabled)],
    responses=error_responses(demo_status_action),
)
@observe_service("admin.demo_status")
async def demo_status(
    response: Response,
):
    response.headers["Cache-Control"] = "no-store"
    return await demo_status_action()
