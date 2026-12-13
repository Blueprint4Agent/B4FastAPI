import os
from dataclasses import dataclass, field
from urllib.parse import quote

from pydantic import BaseModel, ConfigDict, Field

from .exceptions import RedisConfigurationError


@dataclass(frozen=True, slots=True)
class RedisConfig:
    url: str | None = field(repr=False)
    in_memory: bool

    def __post_init__(self) -> None:
        if not self.in_memory and not self.url:
            raise RedisConfigurationError("REDIS_URL is not configured.")


class RedisSettings(BaseModel):
    model_config = ConfigDict(hide_input_in_errors=True)
    REDIS_IN_MEMORY: bool = Field(
        default_factory=lambda: os.getenv("REDIS_IN_MEMORY", "true").lower() == "true"
    )
    REDIS_HOST: str = Field(default_factory=lambda: os.getenv("REDIS_HOST", "localhost"))
    REDIS_PORT: int = Field(default_factory=lambda: int(os.getenv("REDIS_PORT", "6379")))
    REDIS_DB: int = Field(default_factory=lambda: int(os.getenv("REDIS_DB", "0")))
    REDIS_PASSWORD: str | None = Field(
        default_factory=lambda: os.getenv("REDIS_PASSWORD"), repr=False, exclude=True
    )
    REDIS_URL: str | None = Field(None, repr=False, exclude=True)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        if self.REDIS_PASSWORD:
            redis_url = (
                f"redis://:{quote(self.REDIS_PASSWORD, safe='')}"
                f"@{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"
            )
        else:
            redis_url = f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"
        object.__setattr__(self, "REDIS_URL", redis_url)
