from dataclasses import asdict, dataclass

from app.common.application import ApplicationInfo
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.injection import inject, transactional
from app.modules.auth.authorization.interface import AccessSettings
from app.modules.auth.credential.interface import CredentialModule
from app.modules.auth.identity.interface import IdentityModule
from app.modules.notification.inbox.interface import InboxModule
from app.modules.user.account.interface import AccountModule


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
        user_id = account.id
        owner = await self._identities.bootstrap_owner(data.email)
        if created and owner is None:
            await self._identities.register_bootstrap(user_id, data.email)
            await self._inbox.welcome(user_id)
            owner = user_id
        self._accounts.verify_bootstrap(account, owner, await self._credentials.has_record(user_id))
        return Output(asdict(account))


@inject
async def initialize(
    *,
    operation: BootstrapAccount,
    access: AccessSettings,
    application: ApplicationInfo,
) -> dict:
    access.require_bootstrap()
    email, name = application.bootstrap_profile()
    output = await operation.execute(Input(email, name))
    return output.result
