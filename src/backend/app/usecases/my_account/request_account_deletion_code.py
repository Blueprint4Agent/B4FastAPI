from dataclasses import dataclass, field

from app.common.exceptions import operation_failure
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.injection import transactional
from app.modules.auth.authorization.interface import AccessSettings
from app.modules.auth.verification.interface import VerificationModule
from app.modules.notification.mail.interface import MailModule
from app.modules.user.account.exceptions import DeletionCodeSendFailed
from app.modules.user.account.interface import AccountModule, MailRecipient


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    language: str


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    expires_in: int
    retry_after: int
    recipient: MailRecipient = field(repr=False)


class RequestAccountDeletionCode(BaseUseCase[Input, Output]):
    def __init__(
        self,
        user: AccountModule,
        verification: VerificationModule,
        mail: MailModule,
        access: AccessSettings,
    ):
        self._user = user
        self._verification = verification
        self._mail = mail
        self._access = access

    def before_execute(self, data: Input) -> None:
        self._access.require_email()

    @operation_failure(DeletionCodeSendFailed)
    @transactional
    async def execute(self, data: Input) -> Output:
        user = await self._user.deletion_recipient(data.user_id)
        window = self._verification.code_window()
        return Output(
            expires_in=window.expires_in,
            retry_after=window.retry_after,
            recipient=user.mail_recipient(),
        )

    async def after_commit(self, data: Input, result: Output) -> None:
        recipient = result.recipient
        code = await self._verification.issue_deletion_code(recipient.user_id)
        await self._mail.account_deletion(recipient.email, recipient.name, code, data.language)
