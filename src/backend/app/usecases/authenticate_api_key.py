from dataclasses import dataclass, field

from app.common.transaction import transactional
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.api_key.interface import APIKeyModule
from app.modules.credential.interface import CredentialModule
from app.modules.identity.interface import IdentityModule
from app.modules.user.interface import UserInfo, UserModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    api_key: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    user: UserInfo
    has_password: bool
    oauth_providers: tuple[str, ...]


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
        return Output(
            user=user,
            has_password=await self._credential.has_password(user.id),
            oauth_providers=await self._identity.connected_providers(user.id),
        )
