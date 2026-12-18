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


class ResendVerificationEmail(BaseUseCase[Input, Output]):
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

    def before_execute(self, data: Input) -> Output | None:
        self._access.require_login()
        if not self._access.email:
            return Output()
        return None

    @transactional
    async def execute(self, data: Input) -> Output:
        user_id = await self._identity.resolve_email(data.email)
        user = await self._user.verification_recipient(user_id)
        return Output(recipient=user.mail_recipient() if user is not None else None)

    async def after_commit(self, data: Input, result: Output) -> None:
        recipient = result.recipient
        if recipient is None:
            return
        token = await self._verification.issue(recipient.user_id)
        await self._mail.request_verification(recipient.email, recipient.name, token, data.language)
