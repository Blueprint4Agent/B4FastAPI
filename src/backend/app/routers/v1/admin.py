from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Response
from pydantic import AliasChoices, BaseModel, Field

from app.http.dependencies.authentication import AdminUser
from app.http.dependencies.query import DEFAULT_PAGE_SIZE, PageQuery, PageSizeQuery, SearchQuery
from app.http.observation import observe_service
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.responses import AdminUserListResponse
from app.routers.common.types import UserRole
from app.usecases.admin.demo_access import require_demo_enabled
from app.usecases.admin.demo_status import GetDemoStatus, Input as GetDemoStatusInput
from app.usecases.admin.demo_users import Input as ListDemoUsersInput, ListDemoUsers
from app.usecases.admin.status import GetStatus, Input as GetStatusInput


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
    STRIPE_ENABLED: bool = Field(validation_alias=AliasChoices("BILLING_ENABLED", "STRIPE_ENABLED"))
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


DEMO_ERRORS = ("ADMIN_DEMO_DISABLED", "ADMIN_DEMO_FAILED")

router = APIRouter()


@router.get(
    "/status",
    response_model=AdminStatusResponse,
    responses=error_responses("ADMIN_STATUS_FAILED"),
)
@observe_service("admin.status")
@inject
async def status(response: Response, current_user: AdminUser, *, operation: GetStatus):
    response.headers["Cache-Control"] = "no-store"
    return (await operation.execute(GetStatusInput())).result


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
