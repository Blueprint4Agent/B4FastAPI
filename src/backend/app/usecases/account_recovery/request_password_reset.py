from dataclasses import dataclass

from app.common.domain.email import Email
from app.common.transaction import Transactions, transactional
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.injection import inject
from app.modules.authorization.interface import AccessSettings
from app.modules.identity.interface import IdentityModule
from app.modules.notification.interface import NotificationModule
from app.modules.user.interface import UserModule
from app.modules.verification.interface import VerificationModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    email: Email
    language: str


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    user_id: int | None = None
    email: str = ""
    name: str = ""


class RequestPasswordReset(BaseUseCase[Input, Output]):
    def __init__(
        self,
        identity: IdentityModule,
        user: UserModule,
        verification: VerificationModule,
        notification: NotificationModule,
    ):
        self._identity = identity
        self._user = user
        self._verification = verification
        self._notification = notification

    @transactional
    async def execute(self, data: Input) -> Output:
        user_id = await self._identity.resolve_email(data.email)
        recipient = await self._user.reset_recipient(user_id)
        if recipient is None:
            return Output()
        return Output(recipient.id, recipient.email, recipient.name)

    async def after_commit(self, data: Input, result: Output) -> None:
        if result.user_id is not None:
            token = await self._verification.issue_reset(result.user_id)
            await self._notification.request_password_reset(
                result.email, result.name, token, data.language
            )


@errors("LOGIN_DISABLED", "EMAIL_DISABLED")
@inject
async def request_reset(
    *,
    email: Email | str,
    language: str,
    operation: RequestPasswordReset,
    transactions: Transactions,
    access: AccessSettings,
) -> None:
    data = Input(Email.parse(email), language)
    access.require_email()
    await transactions.execute(operation, data)
