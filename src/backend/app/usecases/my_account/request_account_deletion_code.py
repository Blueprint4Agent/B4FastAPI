from dataclasses import dataclass

from app.common.exceptions import operation_failure
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.injection import transactional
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
    window: tuple[int, int]
    user_id: int
    email: str
    name: str


@errors(
    "LOGIN_DISABLED",
    "EMAIL_DISABLED",
    "ACCOUNT_DELETE_CODE_THROTTLED",
    "ACCOUNT_DELETE_CODE_SEND_FAILED",
)
class RequestAccountDeletionCode(BaseUseCase[Input, Output]):
    def __init__(
        self,
        user: UserModule,
        verification: VerificationModule,
        notification: NotificationModule,
        access: AccessSettings,
    ):
        self._user = user
        self._verification = verification
        self._notification = notification
        self._access = access

    def before_execute(self, data: Input) -> None:
        self._access.require_email()

    @operation_failure(DeletionCodeSendFailed)
    @transactional
    async def execute(self, data: Input) -> Output:
        user = await self._user.deletion_recipient(data.user_id)
        return Output(self._verification.code_window(), user.id, user.email, user.name)

    async def after_commit(self, data: Input, result: Output) -> None:
        code = await self._verification.issue_deletion_code(result.user_id)
        await self._notification.account_deletion(result.email, result.name, code, data.language)
