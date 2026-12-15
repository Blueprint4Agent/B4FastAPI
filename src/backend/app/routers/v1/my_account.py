from fastapi import APIRouter, Depends, Query, Request, Response, status
from pydantic import BaseModel, Field, field_validator, model_validator

from app.deps import get_current_session_user, get_current_user
from app.routers.account import (
    EMAIL_PATTERN,
    KeyboardShortcuts,
    ResetPasswordResponse,
    UserResponse,
)
from app.routers.account_http import email_language, preferred_language
from app.routers.cookies import clear_refresh_cookies
from app.routers.openapi import error_responses
from app.routers.profile_location import LOCATION_CODES
from app.usecases.account_validation import validate_password
from app.usecases.my_account.change_password import change_password as change_password_action
from app.usecases.my_account.delete_account import delete_account
from app.usecases.my_account.photo import delete_photo, read_photo, upload_photo
from app.usecases.my_account.profile import update_profile
from app.usecases.my_account.request_account_deletion_code import (
    request_deletion_code as request_deletion_code_action,
)
from app.usecases.my_account.request_password_change_code import request_password_code
from app.usecases.my_account.verify_account_deletion_code import (
    verify_deletion_code as verify_deletion_code_action,
)
from app.usecases.my_account.verify_password_change_code import verify_password_code


class DeleteAccountCodeResponse(BaseModel):
    expires_in: int
    retry_after: int


class DeleteAccountForm(BaseModel):
    email: str = Field(pattern=EMAIL_PATTERN, max_length=255)
    code: str = Field(pattern=r"^[0-9]{6}$")


class UpdateProfileForm(BaseModel):
    bio: str | None = Field(default=None, max_length=100)
    location: str | None = Field(
        default=None,
        max_length=100,
        description="Pinned country:region ID selected from the location catalog, or null.",
    )

    @field_validator("bio")
    @classmethod
    def normalize_profile_text(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None

    keyboard_shortcuts: KeyboardShortcuts | None = None
    name: str | None = Field(default=None, min_length=2, max_length=50)
    profile_image_url: str | None = Field(
        default=None,
        deprecated=True,
        description="Use PUT/DELETE /auth/me/photo; legacy PATCH photo writes are rejected.",
    )

    @field_validator("location")
    @classmethod
    def validate_location(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        if value not in LOCATION_CODES:
            raise ValueError("Select a supported country and region.")
        return value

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
    code: str = Field(pattern=r"^[0-9]{6}$")


class ChangePasswordForm(BaseModel):
    code: str = Field(pattern=r"^[0-9]{6}$")
    password: str = Field(min_length=8, max_length=24)

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        validate_password(value)
        return value


router = APIRouter()


@router.get("/me", response_model=UserResponse, responses=error_responses(auth="user"))
async def me(current_user: UserResponse = Depends(get_current_user)) -> UserResponse:
    return current_user


@router.patch(
    "/me",
    response_model=UserResponse,
    responses=error_responses(update_profile, auth="user"),
)
async def update_me(
    form: UpdateProfileForm,
    current_user: UserResponse = Depends(get_current_user),
):
    return await update_profile(current_user.id, form.model_dump(exclude_unset=True))


@router.post(
    "/me/password/code",
    response_model=DeleteAccountCodeResponse,
    responses=error_responses(
        request_password_code,
        auth="session",
        include=(request_password_code, verify_password_code),
        client_api_key=True,
    ),
)
async def request_password_change_code(
    request: Request,
    current_user: UserResponse = Depends(get_current_session_user),
) -> DeleteAccountCodeResponse:
    expires, retry = await request_password_code(
        current_user.id, email_language(request.headers.get("X-App-Language"))
    )
    return DeleteAccountCodeResponse(expires_in=expires, retry_after=retry)


@router.post(
    "/me/password/code/verify",
    response_model=ResetPasswordResponse,
    responses=error_responses(
        verify_password_code,
        auth="session",
        include=(request_password_code, verify_password_code),
        client_api_key=True,
    ),
)
async def verify_password_change_code(
    form: VerifyAccountCodeForm,
    current_user: UserResponse = Depends(get_current_session_user),
) -> ResetPasswordResponse:
    await verify_password_code(current_user.id, form.code)
    return ResetPasswordResponse(message="Code verified.")


@router.post(
    "/me/deletion-code/verify",
    response_model=ResetPasswordResponse,
    responses=error_responses(verify_deletion_code_action, auth="session", client_api_key=True),
)
async def verify_deletion_code(
    form: VerifyAccountCodeForm,
    current_user: UserResponse = Depends(get_current_session_user),
) -> ResetPasswordResponse:
    await verify_deletion_code_action(current_user.id, form.code)
    return ResetPasswordResponse(message="Code verified.")


@router.post(
    "/me/password",
    response_model=ResetPasswordResponse,
    responses=error_responses(
        change_password_action,
        auth="session",
        include=(request_password_code, verify_password_code),
        client_api_key=True,
    ),
)
async def change_password(
    form: ChangePasswordForm,
    current_user: UserResponse = Depends(get_current_session_user),
) -> ResetPasswordResponse:
    await change_password_action(user_id=current_user.id, code=form.code, password=form.password)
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
        upload_photo,
        auth="user",
        include=(read_photo, upload_photo),
    ),
)
async def upload_profile_photo(
    request: Request,
    current_user: UserResponse = Depends(get_current_user),
):
    return await upload_photo(current_user.id, request.stream())


@router.get(
    "/me/photo",
    response_class=Response,
    responses={
        **error_responses(
            read_photo,
            auth="user",
            include=(read_photo, upload_photo),
        ),
        status.HTTP_200_OK: {
            "content": {"image/webp": {"schema": {"type": "string", "format": "binary"}}}
        },
    },
)
async def read_profile_photo(
    version: str | None = Query(default=None, max_length=32),
    current_user: UserResponse = Depends(get_current_user),
) -> Response:
    data = await read_photo(current_user.id, version)
    return Response(
        data,
        media_type="image/webp",
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )


@router.delete(
    "/me/photo",
    response_model=UserResponse,
    responses=error_responses(
        delete_photo,
        auth="user",
        include=(read_photo, upload_photo),
    ),
)
async def delete_profile_photo(
    current_user: UserResponse = Depends(get_current_user),
):
    return await delete_photo(current_user.id)


@router.post(
    "/me/deletion-code",
    response_model=DeleteAccountCodeResponse,
    responses=error_responses(request_deletion_code_action, auth="session"),
)
async def request_deletion_code(
    request: Request,
    current_user: UserResponse = Depends(get_current_session_user),
) -> DeleteAccountCodeResponse:
    expires, retry = await request_deletion_code_action(
        current_user.id, preferred_language(request)
    )
    return DeleteAccountCodeResponse(expires_in=expires, retry_after=retry)


@router.delete(
    "/me",
    status_code=status.HTTP_204_NO_CONTENT,
    description="Permanently deletes the current account, credentials, OAuth identities and API keys. Requires bearer authentication, matching email confirmation and a single-use emailed code. Clears refresh cookies; all sessions stop authenticating.",
    responses=error_responses(delete_account, auth="session"),
)
async def delete_me(
    form: DeleteAccountForm,
    request: Request,
    response: Response,
    current_user: UserResponse = Depends(get_current_session_user),
) -> None:
    await delete_account(
        user_id=current_user.id,
        email=form.email,
        code=form.code,
        language=email_language(request.headers.get("accept-language")),
    )
    clear_refresh_cookies(response)
