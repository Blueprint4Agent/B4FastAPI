from dataclasses import dataclass, field

from app.common.transaction import Transactions, transactional
from app.common.usecase import BaseInput, BaseUseCase, errors
from app.injection import inject
from app.modules.api_key.interface import APIKeyModule
from app.modules.credential.interface import CredentialModule
from app.modules.identity.interface import IdentityModule
from app.modules.user.interface import UserModule
from app.usecases.request_access.principal import Principal as Output


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    api_key: str = field(repr=False)


class AuthenticateAPIKey(BaseUseCase[Input, Output]):
    def __init__(
        self,
        keys: APIKeyModule,
        user: UserModule,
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


@errors("API_KEY_INVALID", "USER_NOT_FOUND")
@inject
async def api_key(raw: str, *, operation: AuthenticateAPIKey, transactions: Transactions) -> Output:
    return await transactions.execute(operation, Input(raw))
