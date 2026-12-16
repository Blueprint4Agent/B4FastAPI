from dataclasses import dataclass

from app.common.domain.directory import DirectoryUser
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.injection import transactional
from app.modules.admin.demo.interface import DemoModule
from app.modules.auth.identity.interface import IdentityModule
from app.modules.user.directory.interface import DirectoryModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    pass


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: list[DirectoryUser]


class LoadDemoUsers(BaseUseCase[Input, Output]):
    def __init__(self, demo: DemoModule, directory: DirectoryModule, identities: IdentityModule):
        self._demo = demo
        self._directory = directory
        self._identities = identities

    @transactional
    async def execute(self, data: Input) -> Output:
        accounts = await self._directory.demo_accounts()
        logins = await self._identities.demo_logins()
        return Output(self._demo.mask_users(accounts, logins))
