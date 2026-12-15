from dataclasses import dataclass

from app.common.exceptions import operation_failure
from app.common.transaction import Transactions, transactional
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.injection import inject
from app.modules.authorization.interface import AccessSettings
from app.modules.credential.interface import CredentialModule
from app.modules.notification.interface import NotificationModule
from app.modules.user.exceptions import (
    PasswordCodeSendFailed,
)
from app.modules.user.interface import UserModule
from app.modules.verification.interface import VerificationModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    language: str


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    user_id: int
    email: str
    name: str


class RequestPasswordChangeCode(BaseUseCase[Input, Output]):
    def __init__(
        self,
        user: UserModule,
        credential: CredentialModule,
        verification: VerificationModule,
        notification: NotificationModule,
    ):
        self._user = user
        self._credential = credential
        self._verification = verification
        self._notification = notification

    @transactional
    async def execute(self, data: Input) -> Output:
        owner = await self._credential.password_owner(data.user_id)
        user = await self._user.get_by_id(owner)
        return Output(user.id, user.email, user.name)

    async def after_commit(self, data: Input, result: Output) -> None:
        code = await self._verification.issue_password_code(result.user_id)
        await self._notification.password_change(result.email, result.name, code, data.language)


@operation_failure(PasswordCodeSendFailed)
@errors(
    "LOGIN_DISABLED",
    "EMAIL_DISABLED",
    "INVALID_CREDENTIALS",
    "PASSWORD_CHANGE_CODE_THROTTLED",
    "PASSWORD_CHANGE_CODE_SEND_FAILED",
)
@inject
async def request_password_code(
    user_id: int,
    language: str,
    *,
    operation: RequestPasswordChangeCode,
    transactions: Transactions,
    access: AccessSettings,
    verification: VerificationModule,
) -> tuple[int, int]:
    access.require_email()
    await transactions.execute(operation, Input(user_id, language))
    return verification.code_window()
