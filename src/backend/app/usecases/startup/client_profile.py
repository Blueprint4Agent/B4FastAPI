from dataclasses import dataclass

from app.common.transaction import transactional
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.credential.interface import CredentialModule
from app.modules.identity.interface import IdentityModule
from app.modules.user.interface import AccountModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: dict | None


class ClientProfile(BaseUseCase[Input, Output]):
    def __init__(
        self, accounts: AccountModule, identities: IdentityModule, credentials: CredentialModule
    ):
        self._accounts = accounts
        self._identities = identities
        self._credentials = credentials

    @transactional
    async def execute(self, data: Input) -> Output:
        profile = await self._accounts.find_profile(data.user_id)
        if profile is None:
            return Output(None)
        return Output(
            dict(
                profile,
                has_password=await self._credentials.has_password(data.user_id),
                oauth_providers=await self._identities.connected_providers(data.user_id),
            )
        )
