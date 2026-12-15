from fastapi import APIRouter, Depends, Query, Request, Response, status

from app.deps import get_current_session_user, get_current_user
from app.routers.account_http import email_language, preferred_language
from app.routers.cookies import clear_refresh_cookies
from app.routers.error_contracts import AccountRoute, errors_from
from app.usecases import my_account
from app.usecases.contracts.account import ResetPasswordResponse, UserResponse
from app.usecases.contracts.my_account import (
    ChangePasswordForm,
    DeleteAccountCodeResponse,
    DeleteAccountForm,
    UpdateProfileForm,
    VerifyAccountCodeForm,
)

router = APIRouter(route_class=AccountRoute)


@router.get(
    "/me",
    response_model=UserResponse,
)
async def me(current_user: UserResponse = Depends(get_current_user)) -> UserResponse:
    return current_user


@router.patch(
    "/me",
    response_model=UserResponse,
)
@errors_from(my_account.update_profile)
async def update_me(
    form: UpdateProfileForm,
    current_user: UserResponse = Depends(get_current_user),
) -> UserResponse:
    return await my_account.update_profile(current_user.id, form)


@router.post(
    "/me/password/code",
    response_model=DeleteAccountCodeResponse,
)
@errors_from(my_account.request_password_code)
async def request_password_change_code(
    request: Request,
    current_user: UserResponse = Depends(get_current_session_user),
) -> DeleteAccountCodeResponse:
    expires, retry = await my_account.request_password_code(
        current_user.id, email_language(request.headers.get("X-App-Language"))
    )
    return DeleteAccountCodeResponse(expires_in=expires, retry_after=retry)


@router.post(
    "/me/password/code/verify",
    response_model=ResetPasswordResponse,
)
@errors_from(my_account.verify_password_code)
async def verify_password_change_code(
    form: VerifyAccountCodeForm,
    current_user: UserResponse = Depends(get_current_session_user),
) -> ResetPasswordResponse:
    await my_account.verify_password_code(current_user.id, form.code)
    return ResetPasswordResponse(message="Code verified.")


@router.post(
    "/me/deletion-code/verify",
    response_model=ResetPasswordResponse,
)
@errors_from(my_account.verify_deletion_code)
async def verify_deletion_code(
    form: VerifyAccountCodeForm,
    current_user: UserResponse = Depends(get_current_session_user),
) -> ResetPasswordResponse:
    await my_account.verify_deletion_code(current_user.id, form.code)
    return ResetPasswordResponse(message="Code verified.")


@router.post(
    "/me/password",
    response_model=ResetPasswordResponse,
)
@errors_from(my_account.change_password)
async def change_password(
    form: ChangePasswordForm,
    current_user: UserResponse = Depends(get_current_session_user),
) -> ResetPasswordResponse:
    await my_account.change_password(
        my_account.PasswordInput(current_user.id, form.code, form.password)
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
)
@errors_from(my_account.upload_photo)
async def upload_profile_photo(
    request: Request,
    current_user: UserResponse = Depends(get_current_user),
) -> UserResponse:
    return await my_account.upload_photo(current_user.id, request.stream())


@router.get(
    "/me/photo",
    response_class=Response,
    responses={
        status.HTTP_200_OK: {
            "content": {"image/webp": {"schema": {"type": "string", "format": "binary"}}}
        },
    },
)
@errors_from(my_account.read_photo)
async def read_profile_photo(
    version: str | None = Query(default=None, max_length=32),
    current_user: UserResponse = Depends(get_current_user),
) -> Response:
    data = await my_account.read_photo(current_user.id, version)
    return Response(
        data,
        media_type="image/webp",
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )


@router.delete(
    "/me/photo",
    response_model=UserResponse,
)
@errors_from(my_account.delete_photo)
async def delete_profile_photo(
    current_user: UserResponse = Depends(get_current_user),
) -> UserResponse:
    return await my_account.delete_photo(current_user.id)


@router.post(
    "/me/deletion-code",
    response_model=DeleteAccountCodeResponse,
)
@errors_from(my_account.request_deletion_code)
async def request_deletion_code(
    request: Request,
    current_user: UserResponse = Depends(get_current_session_user),
) -> DeleteAccountCodeResponse:
    expires, retry = await my_account.request_deletion_code(
        current_user.id, preferred_language(request)
    )
    return DeleteAccountCodeResponse(expires_in=expires, retry_after=retry)


@router.delete(
    "/me",
    status_code=status.HTTP_204_NO_CONTENT,
    description="Permanently deletes the current account, credentials, OAuth identities and API keys. Requires bearer authentication, matching email confirmation and a single-use emailed code. Clears refresh cookies; all sessions stop authenticating.",
)
@errors_from(my_account.delete_account)
async def delete_me(
    form: DeleteAccountForm,
    request: Request,
    response: Response,
    current_user: UserResponse = Depends(get_current_session_user),
) -> None:
    data = my_account.DeleteInput(
        current_user.id,
        form.email,
        form.code,
        email_language(request.headers.get("accept-language")),
    )
    await my_account.delete_account(data)
    clear_refresh_cookies(response)
