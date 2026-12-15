from dataclasses import dataclass

from app.common.transaction import Transactions, transactional
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.injection import inject
from app.modules.authorization.interface import AccessSettings, AuthorizationModule
from app.modules.identity.interface import IdentityModule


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
    transactions: Transactions,
    access: AccessSettings,
) -> None:
    if access.requires_bootstrap_check:
        await transactions.execute(operation, Input(user_id))
