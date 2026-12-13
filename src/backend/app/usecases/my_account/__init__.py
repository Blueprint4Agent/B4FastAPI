from collections.abc import AsyncIterable

from app.common.access import access_policy, accounts, credentials, users, users_for_change
from app.common.billing import billing
from app.common.cleanup import cleanup_deleted_tokens
from app.common.database import transactions
from app.common.failures import operation_failure
from app.common.notifications import code_window, notifications, verification
from app.common.profile import profile_photos
from app.common.session import session
from app.common.usecase import errors
from app.modules.user.exceptions import (
    AccountDeletionFailed,
    DeletionCodeSendFailed,
    PasswordChangeFailed,
    PasswordCodeSendFailed,
)
from app.usecases.contracts.account import UserResponse
from app.usecases.contracts.my_account import UpdateProfileForm

from .change_password import ChangePassword, Input as PasswordInput
from .clear_account_tokens import ClearAccountTokens, Input as ClearInput
from .delete_account import DeleteAccount, Input as DeleteInput
from .request_account_deletion_code import Input as DeletionCodeInput, RequestAccountDeletionCode
from .request_password_change_code import Input as PasswordCodeInput, RequestPasswordChangeCode
from .verify_account_deletion_code import Input as VerifyDeletionInput, VerifyAccountDeletionCode
from .verify_password_change_code import Input as VerifyPasswordInput, VerifyPasswordChangeCode


@errors("PROFILE_UPDATE_FAILED")
async def update_profile(user_id: int, form: UpdateProfileForm) -> UserResponse:
    return UserResponse.model_validate(
        await accounts.update_profile(user_id, form.model_dump(exclude_unset=True))
    )


@errors(
    "PROFILE_PHOTO_CONFLICT",
    "PROFILE_UPDATE_FAILED",
    "PROFILE_PHOTO_INVALID",
    "PROFILE_PHOTO_TOO_LARGE",
    "PROFILE_PHOTO_UNAVAILABLE",
)
async def upload_photo(user_id: int, chunks: AsyncIterable[bytes]) -> UserResponse:
    await profile_photos().upload(user_id, chunks)
    return UserResponse.model_validate(await accounts.profile(user_id))


@errors("PROFILE_PHOTO_CONFLICT", "PROFILE_UPDATE_FAILED")
async def delete_photo(user_id: int) -> UserResponse:
    await profile_photos().delete(user_id)
    return UserResponse.model_validate(await accounts.profile(user_id))


@errors("PROFILE_PHOTO_NOT_FOUND", "PROFILE_PHOTO_UNAVAILABLE")
async def read_photo(user_id: int, version: str | None) -> bytes:
    return await profile_photos().read(user_id, version)


@operation_failure(PasswordCodeSendFailed)
@errors(
    "LOGIN_DISABLED",
    "EMAIL_DISABLED",
    "INVALID_CREDENTIALS",
    "PASSWORD_CHANGE_CODE_THROTTLED",
    "PASSWORD_CHANGE_CODE_SEND_FAILED",
)
async def request_password_code(user_id: int, language: str) -> tuple[int, int]:
    access_policy().require_email()
    operation = RequestPasswordChangeCode(users, credentials, verification, notifications())
    await transactions.execute(operation, PasswordCodeInput(user_id, language))
    return code_window()


@operation_failure(PasswordChangeFailed)
@errors(
    "LOGIN_DISABLED", "EMAIL_DISABLED", "PASSWORD_CHANGE_CODE_INVALID", "PASSWORD_CHANGE_FAILED"
)
async def verify_password_code(user_id: int, code: str) -> None:
    access_policy().require_email()
    await VerifyPasswordChangeCode(verification).execute(VerifyPasswordInput(user_id, code))


@operation_failure(DeletionCodeSendFailed)
@errors(
    "LOGIN_DISABLED",
    "EMAIL_DISABLED",
    "ACCOUNT_DELETE_CODE_THROTTLED",
    "ACCOUNT_DELETE_CODE_SEND_FAILED",
)
async def request_deletion_code(user_id: int, language: str) -> tuple[int, int]:
    access_policy().require_email()
    operation = RequestAccountDeletionCode(users, verification, notifications())
    await transactions.execute(operation, DeletionCodeInput(user_id, language))
    return code_window()


@operation_failure(AccountDeletionFailed)
@errors("LOGIN_DISABLED", "EMAIL_DISABLED", "ACCOUNT_DELETE_CODE_INVALID", "ACCOUNT_DELETE_FAILED")
async def verify_deletion_code(user_id: int, code: str) -> None:
    access_policy().require_email()
    await VerifyAccountDeletionCode(verification).execute(VerifyDeletionInput(user_id, code))


@operation_failure(PasswordChangeFailed)
@errors(
    "LOGIN_DISABLED",
    "EMAIL_DISABLED",
    "INVALID_CREDENTIALS",
    "PASSWORD_CHANGE_CODE_INVALID",
    "PASSWORD_CHANGE_FAILED",
)
async def change_password(data: PasswordInput) -> None:
    access_policy().require_email()
    operation = ChangePassword(users_for_change, credentials, verification, session)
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
async def delete_account(data: DeleteInput) -> None:
    access_policy().require_email()
    notify = notifications()
    result = await transactions.execute(DeleteAccount(users, verification, billing, notify), data)
    await profile_photos().cleanup(result.photo)
    cleanup = ClearAccountTokens(session, verification)
    await cleanup_deleted_tokens(cleanup.execute(ClearInput(data.user_id)), data.user_id)
    await notify.wake_delivery()
