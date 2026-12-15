from typing import Annotated

from fastapi import APIRouter, Query, Request, Response, status
from pydantic import BaseModel, Field, field_validator, model_validator

from app.http.dependencies.authentication import CurrentUser, SessionUser
from app.http.dependencies.language import AcceptLanguage, AppLanguage, PreferredLanguage
from app.http.openapi import error_responses
from app.http.responses.cookies import clear_refresh_cookies
from app.injection import inject
from app.routers.common.requests import EmailInput, NicknameInput, PasswordInput
from app.routers.common.responses import ResetPasswordResponse, UserResponse
from app.routers.common.types import KeyboardShortcuts
from app.usecases.my_account.change_password import ChangePassword, Input as ChangePasswordInput
from app.usecases.my_account.delete_account import DeleteAccount, Input as DeleteAccountInput
from app.usecases.my_account.photo import (
    DeletePhoto,
    DeletePhotoInput,
    ReadPhoto,
    ReadPhotoInput,
    UploadPhoto,
    UploadPhotoInput,
)
from app.usecases.my_account.profile import Input as UpdateProfileInput, UpdateProfile
from app.usecases.my_account.request_account_deletion_code import (
    Input as RequestAccountDeletionCodeInput,
    RequestAccountDeletionCode,
)
from app.usecases.my_account.request_password_change_code import (
    Input as RequestPasswordChangeCodeInput,
    RequestPasswordChangeCode,
)
from app.usecases.my_account.verify_account_deletion_code import (
    Input as VerifyAccountDeletionCodeInput,
    VerifyAccountDeletionCode,
)
from app.usecases.my_account.verify_password_change_code import (
    Input as VerifyPasswordChangeCodeInput,
    VerifyPasswordChangeCode,
)


class DeleteAccountCodeResponse(BaseModel):
    expires_in: int
    retry_after: int


VerificationCodeInput = Annotated[str, Field(pattern=r"^[0-9]{6}$")]


class DeleteAccountForm(BaseModel):
    email: EmailInput
    code: VerificationCodeInput


class UpdateProfileForm(BaseModel):
    bio: str | None = Field(default=None, max_length=100)
    location: Annotated[str, Field(max_length=100)] | None = Field(
        default=None,
        description="Pinned country:region ID selected from the location catalog, or null.",
    )

    @field_validator("bio")
    @classmethod
    def normalize_profile_text(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None

    keyboard_shortcuts: KeyboardShortcuts | None = None
    name: NicknameInput | None = None
    profile_image_url: str | None = Field(
        default=None,
        deprecated=True,
        description="Use PUT/DELETE /auth/me/photo; legacy PATCH photo writes are rejected.",
    )

    @field_validator("profile_image_url")
    @classmethod
    def validate_profile_image_url(cls, value: str | None) -> str | None:
        raise ValueError("Use PUT/DELETE /auth/me/photo to change the profile photo.")

    @model_validator(mode="after")
    def validate_fields(self):
        has_name = "name" in self.model_fields_set
        has_profile_image_url = "profile_image_url" in self.model_fields_set
        if (
            not has_name
            and not has_profile_image_url
            and "keyboard_shortcuts" not in self.model_fields_set
            and "bio" not in self.model_fields_set
            and "location" not in self.model_fields_set
        ):
            raise ValueError("At least one field must be provided.")
        if has_name and self.name is None:
            raise ValueError("name cannot be null.")
        return self


class VerifyAccountCodeForm(BaseModel):
    code: VerificationCodeInput


class ChangePasswordForm(BaseModel):
    code: VerificationCodeInput
    password: PasswordInput


EMAIL_ACCESS_ERRORS = ("LOGIN_DISABLED", "EMAIL_DISABLED")
REQUEST_CODE_ERRORS = (
    *EMAIL_ACCESS_ERRORS,
    "INVALID_CREDENTIALS",
    "PASSWORD_CHANGE_CODE_THROTTLED",
    "PASSWORD_CHANGE_CODE_SEND_FAILED",
)
VERIFY_CODE_ERRORS = (
    *EMAIL_ACCESS_ERRORS,
    "PASSWORD_CHANGE_CODE_INVALID",
    "PASSWORD_CHANGE_FAILED",
)
PASSWORD_CLIENT_CODES = (*REQUEST_CODE_ERRORS, *VERIFY_CODE_ERRORS)

READ_PHOTO_ERRORS = ("PROFILE_PHOTO_NOT_FOUND", "PROFILE_PHOTO_UNAVAILABLE")
WRITE_PHOTO_ERRORS = ("PROFILE_PHOTO_CONFLICT", "PROFILE_UPDATE_FAILED")
UPLOAD_PHOTO_ERRORS = (
    *WRITE_PHOTO_ERRORS,
    "PROFILE_PHOTO_INVALID",
    "PROFILE_PHOTO_TOO_LARGE",
    "PROFILE_PHOTO_UNAVAILABLE",
)
PHOTO_CLIENT_CODES = (*READ_PHOTO_ERRORS, *UPLOAD_PHOTO_ERRORS)

router = APIRouter()


@router.get("/me", response_model=UserResponse)
async def me(current_user: CurrentUser):
    return current_user


@router.patch(
    "/me",
    response_model=UserResponse,
    responses=error_responses("PROFILE_UPDATE_FAILED"),
)
@inject
async def update_me(
    form: UpdateProfileForm, current_user: CurrentUser, *, operation: UpdateProfile
):
    return await operation.execute(
        UpdateProfileInput(current_user.id, form.model_dump(exclude_unset=True))
    )


@router.post(
    "/me/password/code",
    response_model=DeleteAccountCodeResponse,
    responses=error_responses(
        *REQUEST_CODE_ERRORS,
        client_codes=PASSWORD_CLIENT_CODES,
        client_api_key=True,
    ),
)
@inject
async def request_password_change_code(
    language: AppLanguage, current_user: SessionUser, *, operation: RequestPasswordChangeCode
) -> DeleteAccountCodeResponse:
    expires, retry = (
        await operation.execute(RequestPasswordChangeCodeInput(current_user.id, language))
    ).window
    return DeleteAccountCodeResponse(expires_in=expires, retry_after=retry)


@router.post(
    "/me/password/code/verify",
    response_model=ResetPasswordResponse,
    responses=error_responses(
        *VERIFY_CODE_ERRORS,
        client_codes=PASSWORD_CLIENT_CODES,
        client_api_key=True,
    ),
)
@inject
async def verify_password_change_code(
    form: VerifyAccountCodeForm, current_user: SessionUser, *, operation: VerifyPasswordChangeCode
) -> ResetPasswordResponse:
    await operation.execute(VerifyPasswordChangeCodeInput(current_user.id, form.code))
    return ResetPasswordResponse(message="Code verified.")


@router.post(
    "/me/deletion-code/verify",
    response_model=ResetPasswordResponse,
    responses=error_responses(
        *EMAIL_ACCESS_ERRORS,
        "ACCOUNT_DELETE_CODE_INVALID",
        "ACCOUNT_DELETE_FAILED",
        client_api_key=True,
    ),
)
@inject
async def verify_deletion_code(
    form: VerifyAccountCodeForm, current_user: SessionUser, *, operation: VerifyAccountDeletionCode
) -> ResetPasswordResponse:
    await operation.execute(VerifyAccountDeletionCodeInput(current_user.id, form.code))
    return ResetPasswordResponse(message="Code verified.")


@router.post(
    "/me/password",
    response_model=ResetPasswordResponse,
    responses=error_responses(
        *EMAIL_ACCESS_ERRORS,
        "INVALID_CREDENTIALS",
        "PASSWORD_CHANGE_CODE_INVALID",
        "PASSWORD_CHANGE_FAILED",
        client_codes=PASSWORD_CLIENT_CODES,
        client_api_key=True,
    ),
)
@inject
async def change_password(
    form: ChangePasswordForm, current_user: SessionUser, *, operation: ChangePassword
) -> ResetPasswordResponse:
    await operation.execute(
        ChangePasswordInput(user_id=current_user.id, code=form.code, password=form.password)
    )
    return ResetPasswordResponse(message="Password changed.")


@router.put(
    "/me/photo",
    response_model=UserResponse,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/octet-stream": {"schema": {"type": "string", "format": "binary"}}
            },
        }
    },
    responses=error_responses(
        *UPLOAD_PHOTO_ERRORS,
        client_codes=PHOTO_CLIENT_CODES,
    ),
)
@inject
async def upload_profile_photo(
    request: Request, current_user: CurrentUser, *, operation: UploadPhoto
):
    return await operation.execute(UploadPhotoInput(current_user.id, request.stream()))


@router.get(
    "/me/photo",
    response_class=Response,
    responses={
        **error_responses(
            *READ_PHOTO_ERRORS,
            client_codes=PHOTO_CLIENT_CODES,
        ),
        status.HTTP_200_OK: {
            "content": {"image/webp": {"schema": {"type": "string", "format": "binary"}}}
        },
    },
)
@inject
async def read_profile_photo(
    current_user: CurrentUser,
    version: str | None = Query(default=None, max_length=32),
    *,
    operation: ReadPhoto,
) -> Response:
    data = (await operation.execute(ReadPhotoInput(current_user.id, version))).content
    return Response(
        data,
        media_type="image/webp",
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )


@router.delete(
    "/me/photo",
    response_model=UserResponse,
    responses=error_responses(*WRITE_PHOTO_ERRORS, client_codes=PHOTO_CLIENT_CODES),
)
@inject
async def delete_profile_photo(current_user: CurrentUser, *, operation: DeletePhoto):
    return await operation.execute(DeletePhotoInput(current_user.id))


@router.post(
    "/me/deletion-code",
    response_model=DeleteAccountCodeResponse,
    responses=error_responses(
        *EMAIL_ACCESS_ERRORS,
        "ACCOUNT_DELETE_CODE_THROTTLED",
        "ACCOUNT_DELETE_CODE_SEND_FAILED",
    ),
)
@inject
async def request_deletion_code(
    language: PreferredLanguage, current_user: SessionUser, *, operation: RequestAccountDeletionCode
) -> DeleteAccountCodeResponse:
    expires, retry = (
        await operation.execute(RequestAccountDeletionCodeInput(current_user.id, language))
    ).window
    return DeleteAccountCodeResponse(expires_in=expires, retry_after=retry)


@router.delete(
    "/me",
    status_code=status.HTTP_204_NO_CONTENT,
    description="Permanently deletes the current account, credentials, OAuth identities and API keys. Requires bearer authentication, matching email confirmation and a single-use emailed code. Clears refresh cookies; all sessions stop authenticating.",
    responses=error_responses(
        *EMAIL_ACCESS_ERRORS,
        "ACCOUNT_DELETE_FAILED",
        "ACCOUNT_BILLING_REVIEW_REQUIRED",
        "ACCOUNT_DELETE_CODE_INVALID",
        "ACCOUNT_DELETE_CONFIRMATION_REQUIRED",
        "LAST_ADMIN_REQUIRED",
    ),
)
@inject
async def delete_me(
    form: DeleteAccountForm,
    language: AcceptLanguage,
    response: Response,
    current_user: SessionUser,
    *,
    operation: DeleteAccount,
) -> None:
    await operation.execute(
        DeleteAccountInput(
            user_id=current_user.id, email=form.email, code=form.code, language=language
        )
    )
    clear_refresh_cookies(response)
