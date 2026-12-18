from datetime import datetime
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

from app.routers.common.types import KeyboardShortcuts, UserRole

Item = TypeVar("Item")


class ResponseModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class PageResponse(ResponseModel, Generic[Item]):
    items: list[Item]
    total: int
    page: int
    page_size: int


class UserResponse(ResponseModel):
    bio: str | None = None
    location: str | None = None
    has_password: bool = False
    id: int
    email: str
    name: str
    role: UserRole
    profile_image_url: str | None = None
    keyboard_shortcuts: KeyboardShortcuts | None = None
    oauth_providers: list[str] = Field(default_factory=list)
    is_verified: bool
    created_at: datetime


class VerificationCodeResponse(ResponseModel):
    expires_in: int
    retry_after: int


class MessageResponse(ResponseModel):
    message: str


class APIKeyResponse(ResponseModel):
    id: int
    name: str
    key_prefix: str
    created_at: datetime
    request_count: int
    last_used_at: datetime | None = None
    expires_at: datetime | None = None
    revoked_at: datetime | None = None


class BillingSetupResponse(ResponseModel):
    id: str
    url: str


class UserRoleStatsResponse(ResponseModel):
    total_users: int
    active_users: int
    admin_users: int
    manager_users: int = 0


class AdminUserResponse(ResponseModel):
    id: int
    email: str
    name: str
    role: UserRole
    is_active: bool
    is_verified: bool
    created_at: datetime
    last_login_at: datetime | None
    login_providers: list[str]


class AdminUserListResponse(PageResponse[AdminUserResponse]):
    summary: UserRoleStatsResponse
