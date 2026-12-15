from dataclasses import dataclass

from app.common.exceptions import operation_failure
from app.common.transaction import Transactions, transactional
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.injection import inject
from app.modules.authorization.interface import AccessSettings
from app.modules.notification.interface import NotificationModule
from app.modules.user.exceptions import (
    DeletionCodeSendFailed,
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


class RequestAccountDeletionCode(BaseUseCase[Input, Output]):
    def __init__(
        self, user: UserModule, verification: VerificationModule, notification: NotificationModule
    ):
        self._user = user
        self._verification = verification
        self._notification = notification

    @transactional
    async def execute(self, data: Input) -> Output:
        user = await self._user.deletion_recipient(data.user_id)
        return Output(user.id, user.email, user.name)

    async def after_commit(self, data: Input, result: Output) -> None:
        code = await self._verification.issue_deletion_code(result.user_id)
        await self._notification.account_deletion(result.email, result.name, code, data.language)


@operation_failure(DeletionCodeSendFailed)
@errors(
    "LOGIN_DISABLED",
    "EMAIL_DISABLED",
    "ACCOUNT_DELETE_CODE_THROTTLED",
    "ACCOUNT_DELETE_CODE_SEND_FAILED",
)
@inject
async def request_deletion_code(
    user_id: int,
    language: str,
    *,
    operation: RequestAccountDeletionCode,
    transactions: Transactions,
    access: AccessSettings,
    verification: VerificationModule,
) -> tuple[int, int]:
    access.require_email()
    await transactions.execute(operation, Input(user_id, language))
    return verification.code_window()
