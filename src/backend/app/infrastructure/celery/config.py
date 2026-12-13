import os

from pydantic import BaseModel, ConfigDict, Field


class CeleryConfig(BaseModel):
    model_config = ConfigDict(hide_input_in_errors=True)
    REDIS_URL: str = Field(repr=False, exclude=True)
    CELERY_BROKER_URL: str = Field(
        default_factory=lambda: os.getenv("CELERY_BROKER_URL", ""), repr=False, exclude=True
    )
    CELERY_QUEUE: str = Field(
        default_factory=lambda: os.getenv("CELERY_QUEUE", "b4fastapi.default")
    )
    CELERY_KEY_PREFIX: str = Field(
        default_factory=lambda: os.getenv("CELERY_KEY_PREFIX", "b4fastapi:celery:")
    )

    EMAIL_QUEUE_MAX_RETRIES: int = Field(
        default_factory=lambda: int(os.getenv("EMAIL_QUEUE_MAX_RETRIES", "3"))
    )
    EMAIL_QUEUE_RETRY_DELAY_SECONDS: int = Field(
        default_factory=lambda: int(os.getenv("EMAIL_QUEUE_RETRY_DELAY_SECONDS", "2"))
    )

    @property
    def celery_broker_url(self) -> str:
        return self.CELERY_BROKER_URL.strip() or self.REDIS_URL
