from dataclasses import dataclass

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.injection import inject, transactional
from app.modules.auth.authorization.interface import AccessSettings, AuthorizationModule
from app.modules.auth.identity.interface import IdentityModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    pass


class AuthorizeAccount(BaseUseCase[Input, Output]):
    def __init__(self, identity: IdentityModule, authorization: AuthorizationModule):
        self._identity = identity
        self._authorization = authorization

    @transactional
    async def execute(self, data: Input) -> Output:
        is_bootstrap = await self._identity.is_bootstrap(data.user_id)
        self._authorization.authorize_account(is_bootstrap=is_bootstrap)
        return Output()


@inject
async def authorize_account(
    user_id: int,
    *,
    operation: AuthorizeAccount,
    access: AccessSettings,
) -> None:
    if access.requires_bootstrap_check:
        await operation.execute(Input(user_id))
