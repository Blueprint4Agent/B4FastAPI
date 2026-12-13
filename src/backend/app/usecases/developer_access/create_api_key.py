from dataclasses import dataclass, field
from datetime import datetime

from app.common.transaction import transactional
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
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
