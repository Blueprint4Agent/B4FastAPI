import os
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class SessionConfig(BaseModel):
    model_config = ConfigDict(hide_input_in_errors=True)
    SECRET_KEY: str = Field(
        default_factory=lambda: os.getenv("SECRET_KEY", "CHANGE_ME"), repr=False, exclude=True
    )
    ALGORITHM: str = Field(default_factory=lambda: os.getenv("ALGORITHM", "HS256"))
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(
        default_factory=lambda: int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))
    )
    REFRESH_TOKEN_EXPIRE_DAYS: int = Field(
        default_factory=lambda: int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))
    )
    APP_MODE: Literal["development", "production"]

    def model_post_init(self, context: object) -> None:
        self.validate_signing_key()

    def validate_signing_key(self) -> None:
        if self.APP_MODE == "production":
            minimum_bytes = {"HS256": 32, "HS384": 48, "HS512": 64}.get(self.ALGORITHM)
            key = self.SECRET_KEY
            if (
                minimum_bytes is None
                or key != key.strip()
                or key.upper().startswith("CHANGE_ME")
                or len(key.encode("utf-8")) < minimum_bytes
            ):
                raise ValueError(
                    "Production SECRET_KEY must be a unique random key without surrounding "
                    "whitespace or example placeholders; HS256/HS384/HS512 require at least "
                    "32/48/64 UTF-8 bytes respectively."
                )
