from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.injection import transactional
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


@errors("API_KEY_NOT_FOUND", "API_KEY_UPDATE_FAILED")
class UpdateAPIKeyStatus(BaseUseCase[Input, Output]):
    def __init__(self, keys: APIKeyModule, publish_key: KeyPublisher):
        self._keys = keys
        self._publish_key = publish_key

    @transactional
    async def execute(self, data: Input) -> Output:
        return Output(await self._keys.set_enabled(data.user_id, data.key_id, data.enabled))

    async def after_commit(self, data: Input, result: Output) -> None:
        await self._publish_key(data.user_id, APIKeyRealtimeEventType.STATUS_UPDATED, result.key)
