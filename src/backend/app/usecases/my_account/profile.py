from dataclasses import dataclass

from app.common.transaction import Transactions, transactional
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.injection import inject
from app.modules.credential.interface import CredentialModule
from app.modules.identity.interface import IdentityModule
from app.modules.user.interface import AccountModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    changes: dict | None = None


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: dict


class Profile(BaseUseCase[Input, Output]):
    def __init__(
        self, accounts: AccountModule, identities: IdentityModule, credentials: CredentialModule
    ):
        self._accounts = accounts
        self._identities = identities
        self._credentials = credentials

    @transactional
    async def execute(self, data: Input) -> Output:
        if data.changes is not None:
            profile = await self._accounts.update_profile(data.user_id, data.changes)
        else:
            profile = await self._accounts.profile(data.user_id)
        return Output(
            dict(
                profile,
                has_password=await self._credentials.has_password(data.user_id),
                oauth_providers=await self._identities.connected_providers(data.user_id),
            )
        )


@inject
async def _profile(
    user_id: int,
    changes: dict | None = None,
    *,
    operation: Profile,
    transactions: Transactions,
) -> dict:
    result = await transactions.execute(operation, Input(user_id, changes))
    return result.result


@errors("PROFILE_UPDATE_FAILED")
async def update_profile(user_id: int, changes: dict) -> dict:
    return await _profile(user_id, changes)
