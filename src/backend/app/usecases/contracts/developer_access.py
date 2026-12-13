from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class APIKeyCreateForm(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    expires_at: datetime | None = None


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


class APIKeyCreateResponse(BaseModel):
    api_key: str
    key: APIKeyResponse


class APIKeysResponse(BaseModel):
    items: list[APIKeyResponse]


class APIKeyStatusUpdateForm(BaseModel):
    enabled: bool
