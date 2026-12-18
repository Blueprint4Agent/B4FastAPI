from fastapi import APIRouter
from pydantic import Field

from app.http.dependencies.language import PreferredLanguage
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.requests import EmailInput, NicknameInput, PasswordInput, RequestModel
from app.routers.common.responses import MessageResponse, ResponseModel, UserResponse
from app.usecases.registration.register_user import Input as RegisterUserInput, RegisterUser
from app.usecases.registration.resend_verification_email import (
    Input as ResendVerificationEmailInput,
    ResendVerificationEmail,
)
from app.usecases.registration.verify_email import Input as VerifyEmailInput, VerifyEmail


class SignupForm(RequestModel):
    email: EmailInput
    name: NicknameInput
    password: PasswordInput


class VerifyEmailForm(RequestModel):
    token: str = Field(min_length=16, max_length=512)


class VerifyEmailResponse(ResponseModel):
    message: str
    user: UserResponse


class ResendVerificationForm(RequestModel):
    email: EmailInput


router = APIRouter()


@router.post(
    "/signup",
    response_model=UserResponse,
    responses=error_responses("LOGIN_DISABLED", "EMAIL_ALREADY_EXISTS", "SIGNUP_FAILED"),
)
@inject
async def signup(
    language: PreferredLanguage, form: SignupForm, *, operation: RegisterUser
) -> UserResponse:
    output = await operation.execute(
        RegisterUserInput(
            email=form.email, name=form.name, password=form.password, language=language
        )
    )
    return UserResponse.model_validate(output)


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
    response_model=MessageResponse,
    responses=error_responses("LOGIN_DISABLED"),
)
@inject
async def resend_verification_email(
    language: PreferredLanguage, form: ResendVerificationForm, *, operation: ResendVerificationEmail
) -> MessageResponse:
    await operation.execute(ResendVerificationEmailInput(email=form.email, language=language))
    return MessageResponse(
        message="If an unverified account exists, a verification email has been sent.",
    )
