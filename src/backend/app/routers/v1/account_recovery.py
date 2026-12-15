from fastapi import APIRouter, Request
from pydantic import BaseModel, Field, field_validator

from app.routers.account import EMAIL_PATTERN, ResetPasswordResponse
from app.routers.account_http import preferred_language
from app.routers.openapi import error_responses
from app.usecases.account_recovery.request_password_reset import request_reset
from app.usecases.account_recovery.reset_password import reset
from app.usecases.account_validation import validate_password


class ForgotPasswordForm(BaseModel):
    email: str = Field(pattern=EMAIL_PATTERN, max_length=255)


class ForgotPasswordResponse(BaseModel):
    message: str


class ResetPasswordForm(BaseModel):
    token: str = Field(min_length=16, max_length=512)
    password: str = Field(min_length=8, max_length=24)

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        validate_password(value)
        return value


router = APIRouter()


@router.post(
    "/forgot-password",
    response_model=ForgotPasswordResponse,
    responses=error_responses(request_reset),
)
async def forgot_password(
    request: Request,
    form: ForgotPasswordForm,
) -> ForgotPasswordResponse:
    await request_reset(email=form.email, language=preferred_language(request))
    return ForgotPasswordResponse(
        message="If the account exists, a password reset email has been sent.",
    )


@router.post(
    "/reset-password",
    response_model=ResetPasswordResponse,
    responses=error_responses(reset),
)
async def reset_password(
    form: ResetPasswordForm,
) -> ResetPasswordResponse:
    await reset(token=form.token, password=form.password)
    return ResetPasswordResponse(message="Password reset completed successfully.")
