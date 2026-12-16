from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.user.account.interface import AccountModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    pass


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    stats: dict


class GetRoleStats(BaseUseCase[Input, Output]):
    def __init__(self, accounts: AccountModule):
        self._accounts = accounts

    async def execute(self, data: Input) -> Output:
        return Output(await self._accounts.role_stats())
