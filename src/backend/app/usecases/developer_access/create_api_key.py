from dataclasses import dataclass, field
from datetime import datetime

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.injection import transactional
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
    def __init__(self, keys: APIKeyModule, publish_key: KeyPublisher):
        self._keys = keys
        self._publish_key = publish_key

    @transactional(integrity_error=KeyCreationFailed)
    async def execute(self, data: Input) -> Output:
        raw, key = await self._keys.create(data.user_id, data.name, data.expires_at)
        return Output(raw, key)

    async def after_commit(self, data: Input, result: Output) -> None:
        await self._publish_key(data.user_id, APIKeyRealtimeEventType.CREATED, result.key)
