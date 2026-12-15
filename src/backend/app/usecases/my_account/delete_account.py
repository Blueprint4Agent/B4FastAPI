from dataclasses import dataclass, field

from app.common.domain.email import Email
from app.common.exceptions import operation_failure
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.injection import transactional
from app.modules.authorization.interface import AccessSettings
from app.modules.billing.interface import BillingModule
from app.modules.notification.interface import NotificationModule
from app.modules.profile_photo.interface import ProfilePhotoModule
from app.modules.session.domain.token import TokenCleanup
from app.modules.user.exceptions import (
    AccountDeletionFailed,
)
from app.modules.user.interface import UserModule
from app.modules.verification.interface import VerificationModule

from .clear_account_tokens import ClearAccountTokens, Input as ClearInput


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
    photo: dict | None = field(repr=False)


@errors(
    "LOGIN_DISABLED",
    "EMAIL_DISABLED",
    "ACCOUNT_DELETE_FAILED",
    "ACCOUNT_BILLING_REVIEW_REQUIRED",
    "ACCOUNT_DELETE_CODE_INVALID",
    "ACCOUNT_DELETE_CONFIRMATION_REQUIRED",
    "LAST_ADMIN_REQUIRED",
)
class DeleteAccount(BaseUseCase[Input, Output]):
    def __init__(
        self,
        user: UserModule,
        verification: VerificationModule,
        billing: BillingModule,
        notification: NotificationModule,
        clear_account_tokens: ClearAccountTokens,
        photos: ProfilePhotoModule,
        cleanup_deleted_tokens: TokenCleanup,
        access: AccessSettings,
    ):
        self._user = user
        self._verification = verification
        self._billing = billing
        self._notification = notification
        self._clear_account_tokens = clear_account_tokens
        self._photos = photos
        self._cleanup_deleted_tokens = cleanup_deleted_tokens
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
        self._notification.record_deletion(user.id, user.email, data.language)
        return Output(await remove())

    async def after_commit(self, data: Input, result: Output) -> None:
        await self._photos.cleanup(result.photo)
        await self._cleanup_deleted_tokens(
            self._clear_account_tokens.execute(ClearInput(data.user_id)), data.user_id
        )
        await self._notification.wake_delivery()
