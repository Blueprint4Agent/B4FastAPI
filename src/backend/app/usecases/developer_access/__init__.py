from app.bindings.access import keys
from app.bindings.events import APIKeyRealtimeEventType, publish_key
from app.common.providers.database import transactions
from app.common.usecase import errors
from app.modules.api_key.exceptions import KeyCreationFailed
from app.usecases.contracts.developer_access import (
    APIKeyCreateResponse,
    APIKeyResponse,
    APIKeysResponse,
)

from .create_api_key import CreateAPIKey, Input as CreateInput
from .delete_api_key import DeleteAPIKey, Input as DeleteInput
from .list_api_keys import Input as ListInput, ListAPIKeys
from .update_api_key_status import Input as StatusInput, UpdateAPIKeyStatus


@errors("API_KEY_CREATE_FAILED", "API_KEY_NAME_ALREADY_EXISTS")
async def create(data: CreateInput) -> APIKeyCreateResponse:
    result = await transactions.execute(CreateAPIKey(keys), data, integrity_error=KeyCreationFailed)
    await publish_key(data.user_id, APIKeyRealtimeEventType.CREATED, result.key)
    return APIKeyCreateResponse.model_validate(result, from_attributes=True)


async def list_keys(user_id: int) -> APIKeysResponse:
    result = await transactions.execute(ListAPIKeys(keys), ListInput(user_id))
    return APIKeysResponse.model_validate(result, from_attributes=True)


@errors("API_KEY_NOT_FOUND")
async def delete(data: DeleteInput) -> APIKeyResponse:
    result = await transactions.execute(DeleteAPIKey(keys), data)
    await publish_key(data.user_id, APIKeyRealtimeEventType.DELETED, result.key)
    return APIKeyResponse.model_validate(result.key)


@errors("API_KEY_NOT_FOUND", "API_KEY_UPDATE_FAILED")
async def update_status(data: StatusInput) -> APIKeyResponse:
    result = await transactions.execute(UpdateAPIKeyStatus(keys), data)
    await publish_key(data.user_id, APIKeyRealtimeEventType.STATUS_UPDATED, result.key)
    return APIKeyResponse.model_validate(result.key)
