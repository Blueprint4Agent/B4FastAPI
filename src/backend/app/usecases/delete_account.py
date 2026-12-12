from dataclasses import dataclass, field

from app.common.transaction import transactional
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.billing.interface import BillingModule
from app.modules.notification.interface import NotificationModule
from app.modules.user.interface import UserModule
from app.modules.verification.interface import VerificationModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    email: str
    code: str = field(repr=False)
    language: str


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    photo: dict | None = field(repr=False)


class DeleteAccount(BaseUseCase[Input, Output]):
    def __init__(
        self,
        user: UserModule,
        verification: VerificationModule,
        billing: BillingModule,
        notification: NotificationModule,
    ):
        self._user = user
        self._verification = verification
        self._billing = billing
        self._notification = notification

    @transactional
    async def execute(self, data: Input) -> Output:
        user = await self._user.deletion_recipient(data.user_id, data.email)
        await self._verification.consume_deletion_code(user.id, data.code)
        remove = await self._user.prepare_deletion(user.id, data.email)
        await self._billing.authorize_deletion(user.id)
        self._notification.record_deletion(user.id, user.email, data.language)
        return Output(await remove())
