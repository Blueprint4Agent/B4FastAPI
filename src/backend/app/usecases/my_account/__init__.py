from collections.abc import AsyncIterable

from app.common.exceptions import operation_failure
from app.common.transaction import Transactions
from app.common.usecase import errors
from app.injection import inject
from app.modules.authorization.interface import AccessSettings
from app.modules.notification.interface import NotificationModule
from app.modules.profile_photo.interface import ProfilePhotoModule
from app.modules.session.domain.token import TokenCleanup
from app.modules.user.exceptions import (
    AccountDeletionFailed,
    DeletionCodeSendFailed,
    PasswordChangeFailed,
    PasswordCodeSendFailed,
)
from app.modules.verification.interface import VerificationModule
from app.usecases.contracts.account import UserResponse
from app.usecases.contracts.my_account import UpdateProfileForm

from .change_password import ChangePassword, Input as PasswordInput
from .clear_account_tokens import ClearAccountTokens, Input as ClearInput
from .delete_account import DeleteAccount, Input as DeleteInput
from .profile import Input as ProfileInput, Profile
from .request_account_deletion_code import Input as DeletionCodeInput, RequestAccountDeletionCode
from .request_password_change_code import Input as PasswordCodeInput, RequestPasswordChangeCode
from .verify_account_deletion_code import Input as VerifyDeletionInput, VerifyAccountDeletionCode
from .verify_password_change_code import Input as VerifyPasswordInput, VerifyPasswordChangeCode


@inject
async def _profile(
    user_id: int,
    changes: dict | None = None,
    *,
    operation: Profile,
    transactions: Transactions,
) -> UserResponse:
    result = await transactions.execute(operation, ProfileInput(user_id, changes))
    return UserResponse.model_validate(result.result)


@errors("PROFILE_UPDATE_FAILED")
async def update_profile(user_id: int, form: UpdateProfileForm) -> UserResponse:
    return await _profile(user_id, form.model_dump(exclude_unset=True))


@errors(
    "PROFILE_PHOTO_CONFLICT",
    "PROFILE_UPDATE_FAILED",
    "PROFILE_PHOTO_INVALID",
    "PROFILE_PHOTO_TOO_LARGE",
    "PROFILE_PHOTO_UNAVAILABLE",
)
@inject
async def upload_photo(
    user_id: int, chunks: AsyncIterable[bytes], *, photos: ProfilePhotoModule
) -> UserResponse:
    await photos.upload(user_id, chunks)
    return await _profile(user_id)


@errors("PROFILE_PHOTO_CONFLICT", "PROFILE_UPDATE_FAILED")
@inject
async def delete_photo(user_id: int, *, photos: ProfilePhotoModule) -> UserResponse:
    await photos.delete(user_id)
    return await _profile(user_id)


@errors("PROFILE_PHOTO_NOT_FOUND", "PROFILE_PHOTO_UNAVAILABLE")
@inject
async def read_photo(user_id: int, version: str | None, *, photos: ProfilePhotoModule) -> bytes:
    return await photos.read(user_id, version)


@operation_failure(PasswordCodeSendFailed)
@errors(
    "LOGIN_DISABLED",
    "EMAIL_DISABLED",
    "INVALID_CREDENTIALS",
    "PASSWORD_CHANGE_CODE_THROTTLED",
    "PASSWORD_CHANGE_CODE_SEND_FAILED",
)
@inject
async def request_password_code(
    user_id: int,
    language: str,
    *,
    operation: RequestPasswordChangeCode,
    transactions: Transactions,
    access: AccessSettings,
    verification: VerificationModule,
) -> tuple[int, int]:
    access.require_email()
    await transactions.execute(operation, PasswordCodeInput(user_id, language))
    return verification.code_window()


@operation_failure(PasswordChangeFailed)
@errors(
    "LOGIN_DISABLED", "EMAIL_DISABLED", "PASSWORD_CHANGE_CODE_INVALID", "PASSWORD_CHANGE_FAILED"
)
@inject
async def verify_password_code(
    user_id: int,
    code: str,
    *,
    operation: VerifyPasswordChangeCode,
    access: AccessSettings,
) -> None:
    access.require_email()
    await operation.execute(VerifyPasswordInput(user_id, code))


@operation_failure(DeletionCodeSendFailed)
@errors(
    "LOGIN_DISABLED",
    "EMAIL_DISABLED",
    "ACCOUNT_DELETE_CODE_THROTTLED",
    "ACCOUNT_DELETE_CODE_SEND_FAILED",
)
@inject
async def request_deletion_code(
    user_id: int,
    language: str,
    *,
    operation: RequestAccountDeletionCode,
    transactions: Transactions,
    access: AccessSettings,
    verification: VerificationModule,
) -> tuple[int, int]:
    access.require_email()
    await transactions.execute(operation, DeletionCodeInput(user_id, language))
    return verification.code_window()


@operation_failure(AccountDeletionFailed)
@errors("LOGIN_DISABLED", "EMAIL_DISABLED", "ACCOUNT_DELETE_CODE_INVALID", "ACCOUNT_DELETE_FAILED")
@inject
async def verify_deletion_code(
    user_id: int,
    code: str,
    *,
    operation: VerifyAccountDeletionCode,
    access: AccessSettings,
) -> None:
    access.require_email()
    await operation.execute(VerifyDeletionInput(user_id, code))


@operation_failure(PasswordChangeFailed)
@errors(
    "LOGIN_DISABLED",
    "EMAIL_DISABLED",
    "INVALID_CREDENTIALS",
    "PASSWORD_CHANGE_CODE_INVALID",
    "PASSWORD_CHANGE_FAILED",
)
@inject
async def change_password(
    data: PasswordInput,
    *,
    operation: ChangePassword,
    transactions: Transactions,
    access: AccessSettings,
) -> None:
    access.require_email()
    await transactions.execute(operation, data)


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
    data: DeleteInput,
    *,
    clear_account_tokens: ClearAccountTokens,
    operation: DeleteAccount,
    transactions: Transactions,
    access: AccessSettings,
    photos: ProfilePhotoModule,
    notifications: NotificationModule,
    cleanup_deleted_tokens: TokenCleanup,
) -> None:
    access.require_email()
    result = await transactions.execute(operation, data)
    await photos.cleanup(result.photo)
    await cleanup_deleted_tokens(
        clear_account_tokens.execute(ClearInput(data.user_id)), data.user_id
    )
    await notifications.wake_delivery()
