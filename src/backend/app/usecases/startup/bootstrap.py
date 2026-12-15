from dataclasses import dataclass

from app.common.transaction import Transactions, transactional
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.infrastructure.application.interface import ApplicationInfo
from app.injection import inject
from app.modules.authorization.interface import AccessSettings
from app.modules.credential.interface import CredentialModule
from app.modules.identity.interface import IdentityModule
from app.modules.inbox.interface import InboxModule
from app.modules.user.interface import AccountModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    email: str
    name: str


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    result: dict


class BootstrapAccount(BaseUseCase[Input, Output]):
    def __init__(
        self,
        accounts: AccountModule,
        identities: IdentityModule,
        credentials: CredentialModule,
        inbox: InboxModule,
    ):
        self._accounts = accounts
        self._identities = identities
        self._credentials = credentials
        self._inbox = inbox

    @transactional
    async def execute(self, data: Input) -> Output:
        account, created = await self._accounts.bootstrap(data.email, data.name)
        user_id = account["id"]
        owner = await self._identities.bootstrap_owner(data.email)
        if created and owner is None:
            await self._identities.register_bootstrap(user_id, data.email)
            await self._inbox.welcome(user_id)
            owner = user_id
        self._accounts.verify_bootstrap(account, owner, await self._credentials.has_record(user_id))
        return Output(account)


@inject
async def initialize(
    *,
    operation: BootstrapAccount,
    transactions: Transactions,
    access: AccessSettings,
    application: ApplicationInfo,
) -> dict:
    access.require_bootstrap()
    email, name = application.bootstrap_profile()
    output = await transactions.execute(operation, Input(email, name))
    return output.result
