import os

from pydantic import BaseModel, Field


class VerificationConfig(BaseModel):
    EMAIL_VERIFICATION_TOKEN_EXPIRE_MINUTES: int = Field(
        default_factory=lambda: int(os.getenv("EMAIL_VERIFICATION_TOKEN_EXPIRE_MINUTES", "60"))
    )
    PASSWORD_RESET_TOKEN_EXPIRE_MINUTES: int = Field(
        default_factory=lambda: int(os.getenv("PASSWORD_RESET_TOKEN_EXPIRE_MINUTES", "30"))
    )
