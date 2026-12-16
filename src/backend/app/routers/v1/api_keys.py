from datetime import datetime

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from app.common.logging import get_logger
from app.http.dependencies.authentication import CurrentUser
from app.http.observation import observe_service
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.requests import RequestModel
from app.routers.common.responses import APIKeyResponse
from app.usecases.developer_access.create_api_key import CreateAPIKey, Input as CreateAPIKeyInput
from app.usecases.developer_access.delete_api_key import DeleteAPIKey, Input as DeleteAPIKeyInput
from app.usecases.developer_access.list_api_keys import Input as ListAPIKeysInput, ListAPIKeys
from app.usecases.developer_access.update_api_key_status import (
    Input as UpdateAPIKeyStatusInput,
    UpdateAPIKeyStatus,
)


class APIKeyCreateForm(RequestModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=100)
    expires_at: datetime | None = None


class APIKeyCreateResponse(BaseModel):
    api_key: str
    key: APIKeyResponse


class APIKeysResponse(BaseModel):
    items: list[APIKeyResponse]


class APIKeyStatusUpdateForm(RequestModel):
    enabled: bool


router = APIRouter()
logger = get_logger("app.router.api_key")


@router.post(
    "",
    response_model=APIKeyCreateResponse,
    responses=error_responses("API_KEY_CREATE_FAILED", "API_KEY_NAME_ALREADY_EXISTS"),
)
@observe_service("api_key.create")
@inject
async def create_api_key(
    form: APIKeyCreateForm, current_user: CurrentUser, *, operation: CreateAPIKey
):
    return await operation.execute(
        CreateAPIKeyInput(user_id=current_user.id, name=form.name, expires_at=form.expires_at)
    )


@router.get("", response_model=APIKeysResponse)
@observe_service("api_key.list")
@inject
async def list_api_keys(current_user: CurrentUser, *, operation: ListAPIKeys):
    return await operation.execute(ListAPIKeysInput(current_user.id))


@router.delete(
    "/{api_key_id}",
    response_model=APIKeyResponse,
    responses=error_responses("API_KEY_NOT_FOUND"),
)
@observe_service("api_key.delete")
@inject
async def delete_api_key(api_key_id: int, current_user: CurrentUser, *, operation: DeleteAPIKey):
    return (
        await operation.execute(DeleteAPIKeyInput(user_id=current_user.id, key_id=api_key_id))
    ).key


@router.patch(
    "/{api_key_id}/status",
    response_model=APIKeyResponse,
    responses=error_responses("API_KEY_NOT_FOUND", "API_KEY_UPDATE_FAILED"),
)
@observe_service("api_key.update_status")
@inject
async def update_api_key_status(
    api_key_id: int,
    form: APIKeyStatusUpdateForm,
    current_user: CurrentUser,
    *,
    operation: UpdateAPIKeyStatus,
):
    return (
        await operation.execute(
            UpdateAPIKeyStatusInput(
                user_id=current_user.id, key_id=api_key_id, enabled=form.enabled
            )
        )
    ).key
