from dataclasses import dataclass, field

from .exceptions import DatabaseConfigurationError


@dataclass(frozen=True, slots=True)
class DatabaseConfig:
    url: str = field(repr=False)

    @classmethod
    def from_url(cls, url: str | None) -> "DatabaseConfig":
        if not url:
            raise DatabaseConfigurationError("DATABASE_URL is not configured.")
        return cls(url)
