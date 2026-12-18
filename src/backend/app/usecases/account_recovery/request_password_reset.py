from dataclasses import dataclass, field

from app.common.domain.email import Email
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.injection import transactional
from app.modules.auth.authorization.interface import AccessSettings
from app.modules.auth.identity.interface import IdentityModule
from app.modules.auth.verification.interface import VerificationModule
from app.modules.notification.mail.interface import MailModule
from app.modules.user.account.interface import AccountModule, MailRecipient


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    email: Email
    language: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "email", Email.parse(self.email))


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    recipient: MailRecipient | None = field(default=None, repr=False)


class RequestPasswordReset(BaseUseCase[Input, Output]):
    def __init__(
        self,
        identity: IdentityModule,
        user: AccountModule,
        verification: VerificationModule,
        mail: MailModule,
        access: AccessSettings,
    ):
        self._identity = identity
        self._user = user
        self._verification = verification
        self._mail = mail
        self._access = access

    def before_execute(self, data: Input) -> None:
        self._access.require_email()

    @transactional
    async def execute(self, data: Input) -> Output:
        user_id = await self._identity.resolve_email(data.email)
        user = await self._user.reset_recipient(user_id)
        return Output(recipient=user.mail_recipient() if user is not None else None)

    async def after_commit(self, data: Input, result: Output) -> None:
        recipient = result.recipient
        if recipient is None:
            return
        token = await self._verification.issue_reset(recipient.user_id)
        await self._mail.request_password_reset(
            recipient.email, recipient.name, token, data.language
        )
