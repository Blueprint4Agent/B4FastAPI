from fastapi import APIRouter, Depends

from app.core.observability.logging import get_logger
from app.core.observability.service import observe_service
from app.deps import get_current_user
from app.routers.error_contracts import AccountRoute, errors_from
from app.usecases import developer_access
from app.usecases.contracts.account import UserResponse
from app.usecases.contracts.developer_access import (
    APIKeyCreateForm,
    APIKeyCreateResponse,
    APIKeyResponse,
    APIKeysResponse,
    APIKeyStatusUpdateForm,
)

router = APIRouter(route_class=AccountRoute)
logger = get_logger("app.router.api_key")


@router.post(
    "",
    response_model=APIKeyCreateResponse,
)
@errors_from(developer_access.create)
@observe_service("api_key.create")
async def create_api_key(
    form: APIKeyCreateForm,
    current_user: UserResponse = Depends(get_current_user),
) -> APIKeyCreateResponse:
    return await developer_access.create(
        developer_access.CreateInput(current_user.id, form.name, form.expires_at)
    )


@router.get(
    "",
    response_model=APIKeysResponse,
)
@observe_service("api_key.list")
async def list_api_keys(
    current_user: UserResponse = Depends(get_current_user),
) -> APIKeysResponse:
    return await developer_access.list_keys(current_user.id)


@router.delete(
    "/{api_key_id}",
    response_model=APIKeyResponse,
)
@errors_from(developer_access.delete)
@observe_service("api_key.delete")
async def delete_api_key(
    api_key_id: int,
    current_user: UserResponse = Depends(get_current_user),
) -> APIKeyResponse:
    return await developer_access.delete(developer_access.DeleteInput(current_user.id, api_key_id))


@router.patch(
    "/{api_key_id}/status",
    response_model=APIKeyResponse,
)
@errors_from(developer_access.update_status)
@observe_service("api_key.update_status")
async def update_api_key_status(
    api_key_id: int,
    form: APIKeyStatusUpdateForm,
    current_user: UserResponse = Depends(get_current_user),
) -> APIKeyResponse:
    return await developer_access.update_status(
        developer_access.StatusInput(current_user.id, api_key_id, form.enabled)
    )
