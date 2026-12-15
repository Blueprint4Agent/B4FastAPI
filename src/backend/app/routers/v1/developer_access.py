from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.common.logging import get_logger
from app.deps import get_current_user
from app.routers.account import UserResponse
from app.routers.api_key import APIKeyResponse
from app.routers.observation import observe_service
from app.routers.openapi import error_responses
from app.usecases.developer_access.create_api_key import create
from app.usecases.developer_access.delete_api_key import delete
from app.usecases.developer_access.list_api_keys import list_keys
from app.usecases.developer_access.update_api_key_status import update_status


class APIKeyCreateForm(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    expires_at: datetime | None = None


class APIKeyCreateResponse(BaseModel):
    api_key: str
    key: APIKeyResponse


class APIKeysResponse(BaseModel):
    items: list[APIKeyResponse]


class APIKeyStatusUpdateForm(BaseModel):
    enabled: bool


router = APIRouter()
logger = get_logger("app.router.api_key")


@router.post(
    "",
    response_model=APIKeyCreateResponse,
    responses=error_responses(create, auth="user"),
)
@observe_service("api_key.create")
async def create_api_key(
    form: APIKeyCreateForm,
    current_user: UserResponse = Depends(get_current_user),
):
    return await create(user_id=current_user.id, name=form.name, expires_at=form.expires_at)


@router.get("", response_model=APIKeysResponse, responses=error_responses(auth="user"))
@observe_service("api_key.list")
async def list_api_keys(
    current_user: UserResponse = Depends(get_current_user),
):
    return await list_keys(current_user.id)


@router.delete(
    "/{api_key_id}",
    response_model=APIKeyResponse,
    responses=error_responses(delete, auth="user"),
)
@observe_service("api_key.delete")
async def delete_api_key(
    api_key_id: int,
    current_user: UserResponse = Depends(get_current_user),
):
    return await delete(user_id=current_user.id, key_id=api_key_id)


@router.patch(
    "/{api_key_id}/status",
    response_model=APIKeyResponse,
    responses=error_responses(update_status, auth="user"),
)
@observe_service("api_key.update_status")
async def update_api_key_status(
    api_key_id: int,
    form: APIKeyStatusUpdateForm,
    current_user: UserResponse = Depends(get_current_user),
):
    return await update_status(user_id=current_user.id, key_id=api_key_id, enabled=form.enabled)
