from fastapi import APIRouter
from pydantic import Field

from app.http.dependencies.language import PreferredLanguage
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.requests import EmailInput, PasswordInput, RequestModel
from app.routers.common.responses import MessageResponse
from app.usecases.account_recovery.request_password_reset import (
    Input as RequestPasswordResetInput,
    RequestPasswordReset,
)
from app.usecases.account_recovery.reset_password import Input as ResetPasswordInput, ResetPassword


class ForgotPasswordForm(RequestModel):
    email: EmailInput


class ResetPasswordForm(RequestModel):
    token: str = Field(min_length=16, max_length=512)
    password: PasswordInput


router = APIRouter()


@router.post(
    "/forgot-password",
    response_model=MessageResponse,
    responses=error_responses("LOGIN_DISABLED", "EMAIL_DISABLED"),
)
@inject
async def forgot_password(
    language: PreferredLanguage, form: ForgotPasswordForm, *, operation: RequestPasswordReset
) -> MessageResponse:
    await operation.execute(RequestPasswordResetInput(email=form.email, language=language))
    return MessageResponse(
        message="If the account exists, a password reset email has been sent.",
    )


@router.post(
    "/reset-password",
    response_model=MessageResponse,
    responses=error_responses(
        "LOGIN_DISABLED", "EMAIL_DISABLED", "INVALID_TOKEN", "USER_NOT_FOUND"
    ),
)
@inject
async def reset_password(form: ResetPasswordForm, *, operation: ResetPassword) -> MessageResponse:
    await operation.execute(ResetPasswordInput(token=form.token, password=form.password))
    return MessageResponse(message="Password reset completed successfully.")
