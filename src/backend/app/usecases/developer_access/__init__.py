from app.common.application import KeyPublisher
from app.common.transaction import Transactions
from app.common.usecase import errors
from app.injection import inject
from app.modules.api_key.domain.events import APIKeyRealtimeEventType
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
@inject
async def create(
    data: CreateInput,
    *,
    operation: CreateAPIKey,
    transactions: Transactions,
    publish_key: KeyPublisher,
) -> APIKeyCreateResponse:
    result = await transactions.execute(operation, data, integrity_error=KeyCreationFailed)
    response = APIKeyCreateResponse.model_validate(result, from_attributes=True)
    await publish_key(
        data.user_id, APIKeyRealtimeEventType.CREATED, response.key.model_dump(mode="json")
    )
    return response


@inject
async def list_keys(
    user_id: int, *, operation: ListAPIKeys, transactions: Transactions
) -> APIKeysResponse:
    result = await transactions.execute(operation, ListInput(user_id))
    return APIKeysResponse.model_validate(result, from_attributes=True)


@errors("API_KEY_NOT_FOUND")
@inject
async def delete(
    data: DeleteInput,
    *,
    operation: DeleteAPIKey,
    transactions: Transactions,
    publish_key: KeyPublisher,
) -> APIKeyResponse:
    result = await transactions.execute(operation, data)
    response = APIKeyResponse.model_validate(result.key)
    await publish_key(
        data.user_id, APIKeyRealtimeEventType.DELETED, response.model_dump(mode="json")
    )
    return response


@errors("API_KEY_NOT_FOUND", "API_KEY_UPDATE_FAILED")
@inject
async def update_status(
    data: StatusInput,
    *,
    operation: UpdateAPIKeyStatus,
    transactions: Transactions,
    publish_key: KeyPublisher,
) -> APIKeyResponse:
    result = await transactions.execute(operation, data)
    response = APIKeyResponse.model_validate(result.key)
    await publish_key(
        data.user_id, APIKeyRealtimeEventType.STATUS_UPDATED, response.model_dump(mode="json")
    )
    return response
