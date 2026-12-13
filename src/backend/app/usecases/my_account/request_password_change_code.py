from dataclasses import dataclass

from app.common.transaction import transactional
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.credential.interface import CredentialModule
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
