import os
import sys
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field

from .base_path import normalize_base_path


class ApplicationConfig(BaseModel):
    model_config = ConfigDict(hide_input_in_errors=True)
    ROOT_DIR: Path = Path(__file__).resolve().parents[1]

    APP_NAME: str = Field(default_factory=lambda: os.getenv("APP_NAME", "Blueprint4FastAPI API"))
    APP_MODE: Literal["development", "production"] = Field(
        default_factory=lambda: os.getenv("APP_MODE", "development"), validate_default=True
    )
    APP_LAYOUT: Literal["sidebar", "topnav", "focused"] = Field(
        default_factory=lambda: os.getenv("APP_LAYOUT", "sidebar"), validate_default=True
    )
    APP_ENV: str = Field(default_factory=lambda: os.getenv("APP_ENV", "local"))
    LOG_LEVEL: str = Field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO").upper())
    STARTUP_DISPLAY: Literal["auto", "plain", "off"] = Field(
        default_factory=lambda: os.getenv("STARTUP_DISPLAY", "auto"), validate_default=True
    )
    APP_PORT: int = Field(default_factory=lambda: int(os.getenv("APP_PORT", "8000")))
    APP_BASE_PATH: str = Field(default_factory=lambda: os.getenv("APP_BASE_PATH", ""))
    APP_BASE_URL: str = Field(
        default_factory=lambda: os.getenv("APP_BASE_URL", "http://localhost:5173")
    )
    SWAGGER_ENABLED: bool = Field(
        default_factory=lambda: os.getenv("SWAGGER_ENABLED", "true").lower() == "true"
    )
    CORS_ORIGINS: str = Field(
        default_factory=lambda: os.getenv("CORS_ORIGINS", "http://localhost:5173")
    )
    TRUST_PROXY_HEADERS: bool = Field(
        default_factory=lambda: os.getenv("TRUST_PROXY_HEADERS", "false").lower() == "true"
    )
    DEMO_ENABLED: bool = Field(
        default_factory=lambda: os.getenv("DEMO_ENABLED", "false").lower() == "true"
    )
    LOGIN_ENABLED: bool = Field(
        default_factory=lambda: os.getenv("LOGIN_ENABLED", "true").lower() == "true"
    )
    BOOTSTRAP_USER_EMAIL: str = Field(
        default_factory=lambda: os.getenv("BOOTSTRAP_USER_EMAIL", "demo@example.com")
    )
    BOOTSTRAP_USER_NAME: str = Field(
        default_factory=lambda: os.getenv("BOOTSTRAP_USER_NAME", "Demo User")
    )

    def has_multiple_server_workers(self) -> bool:
        """Recognize Uvicorn CLI/env worker counts before enabling terminal animation."""
        values = [os.getenv("WEB_CONCURRENCY", "1"), os.getenv("UVICORN_WORKERS", "1")]
        for index, arg in enumerate(sys.argv):
            if arg == "--workers" and index + 1 < len(sys.argv):
                values.append(sys.argv[index + 1])
            elif arg.startswith("--workers="):
                values.append(arg.partition("=")[2])
        return any(value.isdigit() and int(value) > 1 for value in values)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        object.__setattr__(self, "APP_BASE_PATH", normalize_base_path(self.APP_BASE_PATH))
        if (
            self.APP_BASE_PATH
            and urlsplit(self.APP_BASE_URL).path.rstrip("/") != self.APP_BASE_PATH
        ):
            raise ValueError("APP_BASE_URL must include APP_BASE_PATH")
        self.validate_runtime_mode()

    def validate_runtime_mode(self) -> None:
        if self.APP_MODE == "production" and not self.LOGIN_ENABLED:
            raise ValueError("APP_MODE=production requires LOGIN_ENABLED=true.")

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]
