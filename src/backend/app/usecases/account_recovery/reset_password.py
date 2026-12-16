from dataclasses import dataclass, field

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.injection import transactional
from app.modules.auth.authorization.interface import AccessSettings
from app.modules.auth.credential.interface import CredentialModule
from app.modules.auth.session.interface import SessionModule
from app.modules.auth.verification.interface import VerificationModule
from app.modules.user.account.interface import AccountChangeModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    token: str = field(repr=False)
    password: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    user_id: int


class ResetPassword(BaseUseCase[Input, Output]):
    def __init__(
        self,
        user: AccountChangeModule,
        credential: CredentialModule,
        verification: VerificationModule,
        session: SessionModule,
        access: AccessSettings,
    ):
        self._user = user
        self._credential = credential
        self._verification = verification
        self._session = session
        self._access = access

    def before_execute(self, data: Input) -> None:
        self._access.require_email()

    @transactional
    async def execute(self, data: Input) -> Output:
        reset_password = self._credential.prepare_reset(data.password)
        user_id = await self._verification.consume_reset(data.token)
        user = await self._user.active_account(user_id)
        await reset_password(user.id)
        return Output(user.id)

    async def after_commit(self, data: Input, result: Output) -> None:
        await self._session.revoke_all(result.user_id)
