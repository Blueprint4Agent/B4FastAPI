from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.injection import transactional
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

    async def after_commit(self, data: Input, result: Output) -> None:
        await self._keys.publish_deleted(data.user_id, result.key)
