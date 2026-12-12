from dataclasses import dataclass

from app.common.transaction import transactional
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.notification.interface import NotificationModule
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
