import os

from pydantic import BaseModel, ConfigDict, Field


class LoginAttemptConfig(BaseModel):
    model_config = ConfigDict(hide_input_in_errors=True)
    LOGIN_FAILED_LIMIT: int = Field(
        default_factory=lambda: int(os.getenv("LOGIN_FAILED_LIMIT", "5"))
    )
    LOGIN_LOCKED_MINUTES: int = Field(
        default_factory=lambda: int(os.getenv("LOGIN_LOCKED_MINUTES", "5"))
    )
