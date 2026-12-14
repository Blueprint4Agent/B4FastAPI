from pydantic import BaseModel, Field, field_validator, model_validator

from app.modules.credential.domain.policy import CredentialPolicy
from app.usecases.contracts.profile_location import LOCATION_CODES

from .account import EMAIL_PATTERN, KeyboardShortcuts


class DeleteAccountCodeResponse(BaseModel):
    expires_in: int
    retry_after: int


class DeleteAccountForm(BaseModel):
    email: str = Field(pattern=EMAIL_PATTERN, max_length=255)
    code: str = Field(pattern=r"^[0-9]{6}$")


class UpdateProfileForm(BaseModel):
    bio: str | None = Field(default=None, max_length=100)
    location: str | None = Field(
        default=None,
        max_length=100,
        description="Pinned country:region ID selected from the location catalog, or null.",
    )

    @field_validator("bio")
    @classmethod
    def normalize_profile_text(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None

    keyboard_shortcuts: KeyboardShortcuts | None = None
    name: str | None = Field(default=None, min_length=2, max_length=50)
    profile_image_url: str | None = Field(
        default=None,
        deprecated=True,
        description="Use PUT/DELETE /auth/me/photo; legacy PATCH photo writes are rejected.",
    )

    @field_validator("location")
    @classmethod
    def validate_location(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        if value not in LOCATION_CODES:
            raise ValueError("Select a supported country and region.")
        return value

    @field_validator("profile_image_url")
    @classmethod
    def validate_profile_image_url(cls, value: str | None) -> str | None:
        raise ValueError("Use PUT/DELETE /auth/me/photo to change the profile photo.")

    @model_validator(mode="after")
    def validate_fields(self):
        has_name = "name" in self.model_fields_set
        has_profile_image_url = "profile_image_url" in self.model_fields_set
        if (
            not has_name
            and not has_profile_image_url
            and "keyboard_shortcuts" not in self.model_fields_set
            and "bio" not in self.model_fields_set
            and "location" not in self.model_fields_set
        ):
            raise ValueError("At least one field must be provided.")
        if has_name and self.name is None:
            raise ValueError("name cannot be null.")
        return self


class VerifyAccountCodeForm(BaseModel):
    code: str = Field(pattern=r"^[0-9]{6}$")


class ChangePasswordForm(BaseModel):
    code: str = Field(pattern=r"^[0-9]{6}$")
    password: str = Field(min_length=8, max_length=24)

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        CredentialPolicy.validate_password(value)
        return value
