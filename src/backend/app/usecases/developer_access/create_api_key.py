from dataclasses import dataclass, field
from datetime import datetime

from app.common.transaction import Transactions, transactional
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.injection import inject
from app.modules.api_key.domain.events import APIKeyRealtimeEventType, KeyPublisher
from app.modules.api_key.exceptions import KeyCreationFailed
from app.modules.api_key.interface import APIKeyInfo, APIKeyModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    name: str
    expires_at: datetime | None


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    api_key: str = field(repr=False)
    key: APIKeyInfo


class CreateAPIKey(BaseUseCase[Input, Output]):
    def __init__(self, keys: APIKeyModule):
        self._keys = keys

    @transactional
    async def execute(self, data: Input) -> Output:
        raw, key = await self._keys.create(data.user_id, data.name, data.expires_at)
        return Output(raw, key)


@errors("API_KEY_CREATE_FAILED", "API_KEY_NAME_ALREADY_EXISTS")
@inject
async def create(
    *,
    user_id: int,
    name: str,
    expires_at: datetime | None,
    operation: CreateAPIKey,
    transactions: Transactions,
    publish_key: KeyPublisher,
) -> Output:
    data = Input(user_id, name, expires_at)
    result = await transactions.execute(operation, data, integrity_error=KeyCreationFailed)
    await publish_key(data.user_id, APIKeyRealtimeEventType.CREATED, result.key)
    return result
