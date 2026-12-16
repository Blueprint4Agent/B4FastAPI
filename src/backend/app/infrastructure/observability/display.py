"""Supply startup presentation data without exposing credentials."""

from collections.abc import Callable
from dataclasses import dataclass

from app.config.runtime import (
    application_config,
    billing_config,
    database_config,
    mail_config,
    oauth_config,
    redis_config,
    storage_config,
)


@dataclass
class DisplayOptions:
    APP_MODE: str
    LOGIN_ENABLED: bool
    STARTUP_DISPLAY: str
    EMAIL_BRAND_NAME: str
    DATABASE_SCHEME: str
    REDIS_IN_MEMORY: bool
    OBJECT_STORAGE_PROVIDER: str
    SMTP_HOST: str
    EMAIL_ENABLED: bool
    OAUTH_ENABLED: bool
    oauth_provider_list: list[str]
    billing_enabled: bool
    billing_provider: str
    billing_live: bool

    multiple_workers: Callable[[], bool]

    def has_multiple_server_workers(self) -> bool:
        return self.multiple_workers()


def display_options() -> DisplayOptions:
    return DisplayOptions(
        multiple_workers=application_config.has_multiple_server_workers,
        APP_MODE=application_config.APP_MODE,
        LOGIN_ENABLED=application_config.LOGIN_ENABLED,
        STARTUP_DISPLAY=application_config.STARTUP_DISPLAY,
        EMAIL_BRAND_NAME=mail_config.EMAIL_BRAND_NAME,
        DATABASE_SCHEME=database_config.DATABASE_URL.partition(":")[0].partition("+")[0],
        REDIS_IN_MEMORY=redis_config.REDIS_IN_MEMORY,
        OBJECT_STORAGE_PROVIDER=storage_config.OBJECT_STORAGE_PROVIDER,
        SMTP_HOST=mail_config.SMTP_HOST,
        EMAIL_ENABLED=mail_config.EMAIL_ENABLED,
        OAUTH_ENABLED=oauth_config.OAUTH_ENABLED,
        oauth_provider_list=oauth_config.oauth_provider_list,
        billing_enabled=billing_config.enabled,
        billing_live=billing_config.livemode,
        billing_provider=billing_config.provider_name,
    )
