from dataclasses import dataclass, field

from app.common.exceptions import operation_failure
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.injection import transactional
from app.modules.authorization.interface import AccessSettings
from app.modules.credential.interface import CredentialModule
from app.modules.session.interface import SessionModule
from app.modules.user.exceptions import (
    PasswordChangeFailed,
)
from app.modules.user.interface import UserChangeModule
from app.modules.verification.interface import VerificationModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    code: str = field(repr=False)
    password: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    user_id: int


@errors(
    "LOGIN_DISABLED",
    "EMAIL_DISABLED",
    "INVALID_CREDENTIALS",
    "PASSWORD_CHANGE_CODE_INVALID",
    "PASSWORD_CHANGE_FAILED",
)
class ChangePassword(BaseUseCase[Input, Output]):
    def __init__(
        self,
        user: UserChangeModule,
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

    @operation_failure(PasswordChangeFailed)
    @transactional
    async def execute(self, data: Input) -> Output:
        user = await self._user.get_by_id(data.user_id)
        change_password = await self._credential.prepare_change(user.id, data.password)
        await self._verification.consume_password_code(user.id, data.code)
        await self._session.revoke_all(user.id)
        await change_password()
        return Output(user.id)
