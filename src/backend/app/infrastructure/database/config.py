import os
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote

from pydantic import BaseModel, ConfigDict, Field

from .exceptions import DatabaseConfigurationError


@dataclass(frozen=True, slots=True)
class DatabaseConfig:
    url: str = field(repr=False)

    @classmethod
    def from_url(cls, url: str | None) -> "DatabaseConfig":
        if not url:
            raise DatabaseConfigurationError("DATABASE_URL is not configured.")
        return cls(url)


class DatabaseSettings(BaseModel):
    model_config = ConfigDict(hide_input_in_errors=True)
    ROOT_DIR: Path = Path(__file__).resolve().parents[2]
    DB_DRIVER: str = Field(default_factory=lambda: os.getenv("DB_DRIVER", "sqlite+aiosqlite"))
    DB_NAME: str = Field(default_factory=lambda: os.getenv("DB_NAME", "template.db"))
    DB_HOST: str = Field(default_factory=lambda: os.getenv("DB_HOST", "localhost"))
    DB_PORT: int = Field(default_factory=lambda: int(os.getenv("DB_PORT", "5432")))
    DB_USER: str = Field(default_factory=lambda: os.getenv("DB_USER", "postgres"))
    DB_PASSWORD: str = Field(
        default_factory=lambda: os.getenv("DB_PASSWORD", "postgres"), repr=False, exclude=True
    )
    DATABASE_URL: str | None = Field(None, repr=False, exclude=True)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        if self.DB_DRIVER.startswith("sqlite"):
            db_file = self.ROOT_DIR / self.DB_NAME
            object.__setattr__(self, "DATABASE_URL", f"{self.DB_DRIVER}:///{db_file.as_posix()}")
        else:
            object.__setattr__(
                self,
                "DATABASE_URL",
                (
                    f"{self.DB_DRIVER}://{quote(self.DB_USER, safe='')}"
                    f":{quote(self.DB_PASSWORD, safe='')}"
                    f"@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"
                ),
            )
