from dataclasses import dataclass, field

from app.common.usecase import BaseInput, BaseUseCase
from app.injection import inject, transactional
from app.modules.api_key.interface import APIKeyModule
from app.modules.auth.credential.interface import CredentialModule
from app.modules.auth.identity.interface import IdentityModule
from app.modules.user.account.interface import AccountModule
from app.usecases.request_access.principal import Principal as Output


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    api_key: str = field(repr=False)


class AuthenticateAPIKey(BaseUseCase[Input, Output]):
    def __init__(
        self,
        keys: APIKeyModule,
        user: AccountModule,
        credential: CredentialModule,
        identity: IdentityModule,
    ):
        self._keys = keys
        self._user = user
        self._credential = credential
        self._identity = identity

    @transactional
    async def execute(self, data: Input) -> Output:
        owner = await self._keys.authenticate(data.api_key)
        user = await self._user.active_account(owner)
        return Output.from_user(
            user,
            has_password=await self._credential.has_password(user.id),
            oauth_providers=await self._identity.connected_providers(user.id),
        )


@inject
async def api_key(raw: str, *, operation: AuthenticateAPIKey) -> Output:
    return await operation.execute(Input(raw))
