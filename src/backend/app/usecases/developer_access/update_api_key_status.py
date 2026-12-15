from dataclasses import dataclass

from app.common.transaction import Transactions, transactional
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.injection import inject
from app.modules.api_key.domain.events import APIKeyRealtimeEventType, KeyPublisher
from app.modules.api_key.interface import APIKeyInfo, APIKeyModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    key_id: int
    enabled: bool


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    key: APIKeyInfo


class UpdateAPIKeyStatus(BaseUseCase[Input, Output]):
    def __init__(self, keys: APIKeyModule):
        self._keys = keys

    @transactional
    async def execute(self, data: Input) -> Output:
        return Output(await self._keys.set_enabled(data.user_id, data.key_id, data.enabled))


@errors("API_KEY_NOT_FOUND", "API_KEY_UPDATE_FAILED")
@inject
async def update_status(
    *,
    user_id: int,
    key_id: int,
    enabled: bool,
    operation: UpdateAPIKeyStatus,
    transactions: Transactions,
    publish_key: KeyPublisher,
) -> APIKeyInfo:
    data = Input(user_id, key_id, enabled)
    result = await transactions.execute(operation, data)
    await publish_key(data.user_id, APIKeyRealtimeEventType.STATUS_UPDATED, result.key)
    return result.key
