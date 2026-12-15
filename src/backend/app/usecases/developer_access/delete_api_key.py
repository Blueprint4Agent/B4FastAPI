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


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    key: APIKeyInfo


class DeleteAPIKey(BaseUseCase[Input, Output]):
    def __init__(self, keys: APIKeyModule):
        self._keys = keys

    @transactional
    async def execute(self, data: Input) -> Output:
        return Output(await self._keys.delete(data.user_id, data.key_id))


@errors("API_KEY_NOT_FOUND")
@inject
async def delete(
    *,
    user_id: int,
    key_id: int,
    operation: DeleteAPIKey,
    transactions: Transactions,
    publish_key: KeyPublisher,
) -> APIKeyInfo:
    data = Input(user_id, key_id)
    result = await transactions.execute(operation, data)
    await publish_key(data.user_id, APIKeyRealtimeEventType.DELETED, result.key)
    return result.key
