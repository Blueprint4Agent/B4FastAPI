from fastapi import APIRouter
from pydantic import BaseModel, Field, field_validator

from app.http.dependencies.language import PreferredLanguage
from app.http.openapi import error_responses
from app.routers.common.responses import UserResponse
from app.usecases.account_validation import EMAIL_PATTERN, validate_password
from app.usecases.registration.register_user import signup as signup_action
from app.usecases.registration.resend_verification_email import resend
from app.usecases.registration.verify_email import verify


class SignupForm(BaseModel):
    email: str = Field(pattern=EMAIL_PATTERN, max_length=255)
    name: str = Field(min_length=2, max_length=50)
    password: str = Field(min_length=8, max_length=24)

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        validate_password(value)
        return value


class VerifyEmailForm(BaseModel):
    token: str = Field(min_length=16, max_length=512)


class VerifyEmailResponse(BaseModel):
    message: str
    user: UserResponse


class ResendVerificationForm(BaseModel):
    email: str = Field(pattern=EMAIL_PATTERN, max_length=255)


class ResendVerificationResponse(BaseModel):
    message: str


router = APIRouter()


@router.post("/signup", response_model=UserResponse, responses=error_responses(signup_action))
async def signup(
    language: PreferredLanguage,
    form: SignupForm,
):
    return await signup_action(
        email=form.email,
        name=form.name,
        password=form.password,
        language=language,
    )


@router.post(
    "/verify-email",
    response_model=VerifyEmailResponse,
    responses=error_responses(verify),
)
async def verify_email(
    language: PreferredLanguage,
    form: VerifyEmailForm,
) -> VerifyEmailResponse:
    user = await verify(token=form.token, language=language)
    return VerifyEmailResponse(message="Email verified successfully.", user=user)


@router.post(
    "/resend-verification",
    response_model=ResendVerificationResponse,
    responses=error_responses(resend),
)
async def resend_verification_email(
    language: PreferredLanguage,
    form: ResendVerificationForm,
) -> ResendVerificationResponse:
    await resend(email=form.email, language=language)
    return ResendVerificationResponse(
        message="If an unverified account exists, a verification email has been sent.",
    )
