from dataclasses import dataclass, field

from app.common.transaction import Transactions, transactional
from app.common.usecase import BaseInput, BaseUseCase, errors
from app.injection import inject
from app.modules.credential.interface import CredentialModule
from app.modules.identity.interface import IdentityModule
from app.modules.session.interface import SessionModule
from app.modules.user.interface import UserModule
from app.usecases.request_access.principal import Principal as Output

from .authorize_account import authorize_account


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    access_token: str = field(repr=False)


class AuthenticateUser(BaseUseCase[Input, Output]):
    def __init__(
        self,
        session: SessionModule,
        user: UserModule,
        credential: CredentialModule,
        identity: IdentityModule,
    ):
        self._session = session
        self._user = user
        self._credential = credential
        self._identity = identity

    @transactional
    async def execute(self, data: Input) -> Output:
        user_id = self._session.authenticate(data.access_token)
        user = await self._user.active_account(user_id)
        return Output.from_user(
            user,
            has_password=await self._credential.has_password(user.id),
            oauth_providers=await self._identity.connected_providers(user.id),
        )


@errors("INVALID_TOKEN", "USER_NOT_FOUND", "INSUFFICIENT_ROLE")
@inject
async def bearer(token: str, *, operation: AuthenticateUser, transactions: Transactions) -> Output:
    result = await transactions.execute(operation, Input(token))
    await authorize_account(result.id)
    return result
