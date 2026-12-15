from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.http.dependencies.language import PreferredLanguage
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.requests import EmailInput, PasswordInput
from app.routers.common.responses import ResetPasswordResponse
from app.usecases.account_recovery.request_password_reset import (
    Input as RequestPasswordResetInput,
    RequestPasswordReset,
)
from app.usecases.account_recovery.reset_password import Input as ResetPasswordInput, ResetPassword


class ForgotPasswordForm(BaseModel):
    email: EmailInput


class ForgotPasswordResponse(BaseModel):
    message: str


class ResetPasswordForm(BaseModel):
    token: str = Field(min_length=16, max_length=512)
    password: PasswordInput


router = APIRouter()


@router.post(
    "/forgot-password",
    response_model=ForgotPasswordResponse,
    responses=error_responses("LOGIN_DISABLED", "EMAIL_DISABLED"),
)
@inject
async def forgot_password(
    language: PreferredLanguage, form: ForgotPasswordForm, *, operation: RequestPasswordReset
) -> ForgotPasswordResponse:
    await operation.execute(RequestPasswordResetInput(email=form.email, language=language))
    return ForgotPasswordResponse(
        message="If the account exists, a password reset email has been sent.",
    )


@router.post(
    "/reset-password",
    response_model=ResetPasswordResponse,
    responses=error_responses(
        "LOGIN_DISABLED", "EMAIL_DISABLED", "INVALID_TOKEN", "USER_NOT_FOUND"
    ),
)
@inject
async def reset_password(
    form: ResetPasswordForm, *, operation: ResetPassword
) -> ResetPasswordResponse:
    await operation.execute(ResetPasswordInput(token=form.token, password=form.password))
    return ResetPasswordResponse(message="Password reset completed successfully.")
