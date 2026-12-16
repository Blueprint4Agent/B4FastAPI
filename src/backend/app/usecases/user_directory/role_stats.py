from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.user.directory.interface import DirectoryModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    pass


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    stats: dict


class GetRoleStats(BaseUseCase[Input, Output]):
    def __init__(self, directory: DirectoryModule):
        self._directory = directory

    async def execute(self, data: Input) -> Output:
        return Output(await self._directory.role_stats())
