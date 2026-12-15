from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.http.dependencies.language import PreferredLanguage
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.requests import EmailInput, NicknameInput, PasswordInput
from app.routers.common.responses import UserResponse
from app.usecases.registration.register_user import Input as RegisterUserInput, RegisterUser
from app.usecases.registration.resend_verification_email import (
    Input as ResendVerificationEmailInput,
    ResendVerificationEmail,
)
from app.usecases.registration.verify_email import Input as VerifyEmailInput, VerifyEmail


class SignupForm(BaseModel):
    email: EmailInput
    name: NicknameInput
    password: PasswordInput


class VerifyEmailForm(BaseModel):
    token: str = Field(min_length=16, max_length=512)


class VerifyEmailResponse(BaseModel):
    message: str
    user: UserResponse


class ResendVerificationForm(BaseModel):
    email: EmailInput


class ResendVerificationResponse(BaseModel):
    message: str


router = APIRouter()


@router.post(
    "/signup",
    response_model=UserResponse,
    responses=error_responses("LOGIN_DISABLED", "EMAIL_ALREADY_EXISTS", "SIGNUP_FAILED"),
)
@inject
async def signup(language: PreferredLanguage, form: SignupForm, *, operation: RegisterUser):
    return await operation.execute(
        RegisterUserInput(
            email=form.email, name=form.name, password=form.password, language=language
        )
    )


@router.post(
    "/verify-email",
    response_model=VerifyEmailResponse,
    responses=error_responses(
        "LOGIN_DISABLED", "EMAIL_DISABLED", "INVALID_TOKEN", "USER_NOT_FOUND"
    ),
)
@inject
async def verify_email(
    language: PreferredLanguage, form: VerifyEmailForm, *, operation: VerifyEmail
) -> VerifyEmailResponse:
    user = await operation.execute(VerifyEmailInput(token=form.token, language=language))
    return VerifyEmailResponse(message="Email verified successfully.", user=user)


@router.post(
    "/resend-verification",
    response_model=ResendVerificationResponse,
    responses=error_responses("LOGIN_DISABLED"),
)
@inject
async def resend_verification_email(
    language: PreferredLanguage, form: ResendVerificationForm, *, operation: ResendVerificationEmail
) -> ResendVerificationResponse:
    await operation.execute(ResendVerificationEmailInput(email=form.email, language=language))
    return ResendVerificationResponse(
        message="If an unverified account exists, a verification email has been sent.",
    )
