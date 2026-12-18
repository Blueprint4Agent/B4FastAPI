from datetime import datetime
from typing import Generic, Self, TypeVar

from pydantic import BaseModel, ConfigDict, Field

from app.routers.common.types import KeyboardShortcuts, UserRole

Item = TypeVar("Item")


class PageResponse(BaseModel, Generic[Item]):
    items: list[Item]
    total: int
    page: int
    page_size: int


class UserResponse(BaseModel):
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

    model_config = ConfigDict(from_attributes=True)


class VerificationCodeResponse(BaseModel):
    expires_in: int
    retry_after: int

    @classmethod
    def from_window(cls, window: tuple[int, int]) -> Self:
        expires_in, retry_after = window
        return cls(expires_in=expires_in, retry_after=retry_after)


class MessageResponse(BaseModel):
    message: str


class APIKeyResponse(BaseModel):
    id: int
    name: str
    key_prefix: str
    created_at: datetime
    request_count: int
    last_used_at: datetime | None = None
    expires_at: datetime | None = None
    revoked_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class BillingSetupResponse(BaseModel):
    id: str
    url: str


class UserRoleStatsResponse(BaseModel):
    total_users: int
    active_users: int
    admin_users: int
    manager_users: int = 0


class AdminUserResponse(BaseModel):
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
