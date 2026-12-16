from dataclasses import dataclass, field

from app.common.domain.email import Email
from app.common.domain.photo import PhotoReference
from app.common.exceptions import operation_failure
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.injection import transactional
from app.modules.auth.authorization.interface import AccessSettings
from app.modules.auth.session.interface import SessionModule
from app.modules.auth.verification.interface import VerificationModule
from app.modules.billing.checkout.interface import BillingCheckoutModule
from app.modules.notification.outbox.interface import OutboxModule
from app.modules.user.account.exceptions import AccountDeletionFailed
from app.modules.user.account.interface import AccountModule
from app.modules.user.profile_photo.interface import ProfilePhotoModule


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    email: Email
    code: str = field(repr=False)
    language: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "email", Email.parse(self.email))


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    photo: PhotoReference | None = field(repr=False)


class DeleteAccount(BaseUseCase[Input, Output]):
    def __init__(
        self,
        user: AccountModule,
        verification: VerificationModule,
        billing: BillingCheckoutModule,
        outbox: OutboxModule,
        photos: ProfilePhotoModule,
        session: SessionModule,
        access: AccessSettings,
    ):
        self._user = user
        self._verification = verification
        self._billing = billing
        self._outbox = outbox
        self._photos = photos
        self._session = session
        self._access = access

    def before_execute(self, data: Input) -> None:
        self._access.require_email()

    @operation_failure(AccountDeletionFailed)
    @transactional
    async def execute(self, data: Input) -> Output:
        user = await self._user.deletion_recipient(data.user_id, data.email)
        await self._verification.consume_deletion_code(user.id, data.code)
        remove = await self._user.prepare_deletion(user.id, data.email)
        await self._billing.authorize_deletion(user.id)
        self._outbox.record_deletion(user.id, user.email, data.language)
        return Output(await remove())

    async def after_commit(self, data: Input, result: Output) -> None:
        await self._photos.cleanup(result.photo)
        await self._session.cleanup_deleted(data.user_id)
        await self._verification.cleanup_deleted(data.user_id)
        await self._outbox.wake_delivery()
