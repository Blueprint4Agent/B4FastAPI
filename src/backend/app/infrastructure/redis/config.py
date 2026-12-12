from dataclasses import dataclass, field

from .exceptions import RedisConfigurationError


@dataclass(frozen=True, slots=True)
class RedisConfig:
    url: str | None = field(repr=False)
    in_memory: bool

    def __post_init__(self) -> None:
        if not self.in_memory and not self.url:
            raise RedisConfigurationError("REDIS_URL is not configured.")
