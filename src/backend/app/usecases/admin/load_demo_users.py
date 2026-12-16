from dataclasses import dataclass

from app.common.domain.directory import DirectoryUser
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.injection import transactional
from app.modules.admin.interface import AdminModule
from app.modules.auth.identity.interface import IdentityModule
from app.modules.user.user.interface import UserModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    pass


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: list[DirectoryUser]


class LoadDemoUsers(BaseUseCase[Input, Output]):
    def __init__(self, admin: AdminModule, users: UserModule, identities: IdentityModule):
        self._admin = admin
        self._users = users
        self._identities = identities

    @transactional
    async def execute(self, data: Input) -> Output:
        accounts = await self._users.demo_accounts()
        logins = await self._identities.demo_logins()
        return Output(self._admin.mask_users(accounts, logins))
