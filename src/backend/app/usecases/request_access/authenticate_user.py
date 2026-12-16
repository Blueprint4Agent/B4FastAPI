from dataclasses import dataclass, field

from app.common.usecase import BaseInput, BaseUseCase
from app.injection import inject, transactional
from app.modules.auth.credential.interface import CredentialModule
from app.modules.auth.identity.interface import IdentityModule
from app.modules.auth.session.interface import SessionModule
from app.modules.user.account.interface import AccountModule
from app.usecases.request_access.principal import Principal as Output

from .authorize_account import authorize_account


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    access_token: str = field(repr=False)


class AuthenticateUser(BaseUseCase[Input, Output]):
    def __init__(
        self,
        session: SessionModule,
        user: AccountModule,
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


@inject
async def bearer(token: str, *, operation: AuthenticateUser) -> Output:
    result = await operation.execute(Input(token))
    await authorize_account(result.id)
    return result
