from dataclasses import dataclass

from app.common.transaction import Transactions, transactional
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.injection import inject
from app.modules.api_key.interface import APIKeyInfo, APIKeyModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    items: tuple[APIKeyInfo, ...]


class ListAPIKeys(BaseUseCase[Input, Output]):
    def __init__(self, keys: APIKeyModule):
        self._keys = keys

    @transactional
    async def execute(self, data: Input) -> Output:
        return Output(await self._keys.list_keys(data.user_id))


@inject
async def list_keys(user_id: int, *, operation: ListAPIKeys, transactions: Transactions) -> Output:
    result = await transactions.execute(operation, Input(user_id))
    return result
