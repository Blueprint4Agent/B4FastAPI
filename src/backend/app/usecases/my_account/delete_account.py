from dataclasses import dataclass, field

from app.common.domain.email import Email
from app.common.exceptions import operation_failure
from app.common.transaction import Transactions, transactional
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase, errors
from app.injection import inject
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


@operation_failure(AccountDeletionFailed)
@errors(
    "LOGIN_DISABLED",
    "EMAIL_DISABLED",
    "ACCOUNT_DELETE_FAILED",
    "ACCOUNT_BILLING_REVIEW_REQUIRED",
    "ACCOUNT_DELETE_CODE_INVALID",
    "ACCOUNT_DELETE_CONFIRMATION_REQUIRED",
    "LAST_ADMIN_REQUIRED",
)
@inject
async def delete_account(
    *,
    user_id: int,
    email: Email | str,
    code: str,
    language: str,
    clear_account_tokens: ClearAccountTokens,
    operation: DeleteAccount,
    transactions: Transactions,
    access: AccessSettings,
    photos: ProfilePhotoModule,
    notifications: NotificationModule,
    cleanup_deleted_tokens: TokenCleanup,
) -> None:
    data = Input(user_id, Email.parse(email), code, language)
    access.require_email()
    result = await transactions.execute(operation, data)
    await photos.cleanup(result.photo)
    await cleanup_deleted_tokens(
        clear_account_tokens.execute(ClearInput(data.user_id)), data.user_id
    )
    await notifications.wake_delivery()
