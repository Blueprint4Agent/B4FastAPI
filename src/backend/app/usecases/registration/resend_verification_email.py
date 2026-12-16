from dataclasses import dataclass

from app.common.domain.email import Email
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.injection import transactional
from app.modules.auth.authorization.interface import AccessSettings
from app.modules.auth.identity.interface import IdentityModule
from app.modules.auth.verification.interface import VerificationModule
from app.modules.notification.outbox.interface import NotificationModule
from app.modules.user.user.interface import UserModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    email: Email
    language: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "email", Email.parse(self.email))


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    user_id: int | None = None
    email: str = ""
    name: str = ""


class ResendVerificationEmail(BaseUseCase[Input, Output]):
    def __init__(
        self,
        identity: IdentityModule,
        user: UserModule,
        verification: VerificationModule,
        notification: NotificationModule,
        access: AccessSettings,
    ):
        self._identity = identity
        self._user = user
        self._verification = verification
        self._notification = notification
        self._access = access

    def before_execute(self, data: Input) -> Output | None:
        self._access.require_login()
        if not self._access.email:
            return Output()
        return None

    @transactional
    async def execute(self, data: Input) -> Output:
        user_id = await self._identity.resolve_email(data.email)
        recipient = await self._user.verification_recipient(user_id)
        if recipient is None:
            return Output()
        return Output(recipient.id, recipient.email, recipient.name)

    async def after_commit(self, data: Input, result: Output) -> None:
        if result.user_id is not None:
            token = await self._verification.issue(result.user_id)
            await self._notification.request_verification(
                result.email, result.name, token, data.language
            )
