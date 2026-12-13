from pydantic import BaseModel, Field, field_validator

from app.modules.credential.domain.policy import CredentialPolicy

from .account import EMAIL_PATTERN, UserResponse


class SignupForm(BaseModel):
    email: str = Field(pattern=EMAIL_PATTERN, max_length=255)
    name: str = Field(min_length=2, max_length=50)
    password: str = Field(min_length=8, max_length=24)

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        CredentialPolicy.validate_password(value)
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
