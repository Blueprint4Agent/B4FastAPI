import os

from pydantic import BaseModel, ConfigDict, Field


class MailConfig(BaseModel):
    model_config = ConfigDict(hide_input_in_errors=True)
    APP_BASE_URL: str
    EMAIL_ENABLED: bool = Field(
        default_factory=lambda: os.getenv("EMAIL_ENABLED", "false").lower() == "true"
    )
    EMAIL_FROM: str = Field(default_factory=lambda: os.getenv("EMAIL_FROM", "no-reply@example.com"))
    SMTP_HOST: str = Field(default_factory=lambda: os.getenv("SMTP_HOST", ""))
    SMTP_PORT: int = Field(default_factory=lambda: int(os.getenv("SMTP_PORT", "587")))
    SMTP_USERNAME: str = Field(
        default_factory=lambda: os.getenv("SMTP_USERNAME", os.getenv("SMTP_USER", ""))
    )
    SMTP_PASSWORD: str = Field(
        default_factory=lambda: os.getenv("SMTP_PASSWORD", ""), repr=False, exclude=True
    )
    SMTP_USE_STARTTLS: bool = Field(
        default_factory=lambda: os.getenv("SMTP_USE_STARTTLS", "true").lower() == "true"
    )
    SMTP_USE_SSL: bool = Field(
        default_factory=lambda: os.getenv("SMTP_USE_SSL", "false").lower() == "true"
    )
    SMTP_TIMEOUT_SECONDS: int = Field(
        default_factory=lambda: int(os.getenv("SMTP_TIMEOUT_SECONDS", "10"))
    )
    SMTP_VALIDATE_ON_STARTUP: bool = Field(
        default_factory=lambda: os.getenv("SMTP_VALIDATE_ON_STARTUP", "true").lower() == "true"
    )
    EMAIL_BRAND_NAME: str = Field(default_factory=lambda: os.getenv("EMAIL_BRAND_NAME", "B4A"))

    def get_smtp_validation_errors(self) -> list[str]:
        if not self.EMAIL_ENABLED:
            return []

        errors: list[str] = []
        if not self.SMTP_HOST.strip():
            errors.append("SMTP_HOST is required when EMAIL_ENABLED=true.")
        if self.SMTP_PORT <= 0:
            errors.append("SMTP_PORT must be greater than 0.")
        if not self.EMAIL_FROM.strip():
            errors.append("EMAIL_FROM is required when EMAIL_ENABLED=true.")
        if self.SMTP_USE_SSL and self.SMTP_USE_STARTTLS:
            errors.append("SMTP_USE_SSL and SMTP_USE_STARTTLS cannot both be true.")

        has_username = bool(self.SMTP_USERNAME.strip())
        has_password = bool(self.SMTP_PASSWORD.strip())
        if has_username != has_password:
            errors.append("SMTP_USERNAME and SMTP_PASSWORD must be set together.")

        return errors
