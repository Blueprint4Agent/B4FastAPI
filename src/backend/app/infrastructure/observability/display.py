from collections.abc import Callable
from dataclasses import dataclass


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
    STRIPE_ENABLED: bool
    stripe_live: bool

    multiple_workers: Callable[[], bool]

    def has_multiple_server_workers(self) -> bool:
        return self.multiple_workers()
