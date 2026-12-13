from pydantic import BaseModel, Field, field_validator

from app.modules.credential.domain.policy import CredentialPolicy

from .account import EMAIL_PATTERN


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
        CredentialPolicy.validate_password(value)
        return value
