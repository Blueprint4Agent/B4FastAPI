from dataclasses import dataclass, field

from app.common.transaction import Transactions, transactional
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.injection import inject
from app.modules.authorization.interface import AccessSettings
from app.modules.credential.interface import CredentialModule
from app.modules.session.interface import SessionModule
from app.modules.user.interface import UserChangeModule
from app.modules.verification.interface import VerificationModule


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
        user: UserChangeModule,
        credential: CredentialModule,
        verification: VerificationModule,
        session: SessionModule,
    ):
        self._user = user
        self._credential = credential
        self._verification = verification
        self._session = session

    @transactional
    async def execute(self, data: Input) -> Output:
        reset_password = self._credential.prepare_reset(data.password)
        user_id = await self._verification.consume_reset(data.token)
        user = await self._user.active_account(user_id)
        await reset_password(user.id)
        return Output(user.id)

    async def after_commit(self, data: Input, result: Output) -> None:
        await self._session.revoke_all(result.user_id)


@errors("LOGIN_DISABLED", "EMAIL_DISABLED", "INVALID_TOKEN", "USER_NOT_FOUND")
@inject
async def reset(
    *,
    token: str,
    password: str,
    operation: ResetPassword,
    transactions: Transactions,
    access: AccessSettings,
) -> None:
    data = Input(token, password)
    access.require_email()
    await transactions.execute(operation, data)
