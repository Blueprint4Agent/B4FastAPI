import re

from ..exceptions import (
    ConfirmationRequired,
    EmailNotVerified,
    InvalidCredentials,
    InvalidProfileLocation,
    InvalidRegistration,
    LastAdminRequired,
    OAuthSignupFailed,
    UserNotFound,
)
from .profile_location import LOCATION_CODES


class UserPolicy:
    EMAIL_PATTERN = r"^[^\s@]+@[^\s@]+\.[^\s@]+$"

    @staticmethod
    def normalize_location(value: str | None) -> str | None:
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        if not isinstance(value, str) or value not in LOCATION_CODES:
            raise InvalidProfileLocation()
        return value

    @classmethod
    def validate_registration(cls, email: str, name: str) -> None:
        if (
            not 2 <= len(name) <= 50
            or len(email) > 255
            or not re.fullmatch(cls.EMAIL_PATTERN, email)
        ):
            raise InvalidRegistration()

    @staticmethod
    def require_active(active: bool) -> None:
        if not active:
            raise InvalidCredentials()

    @staticmethod
    def require_verified(verified: bool, required: bool) -> None:
        if required and not verified:
            raise EmailNotVerified()

    @staticmethod
    def can_verify_email(active: bool, verified: bool) -> bool:
        return active and not verified

    @staticmethod
    def require_confirmation(active: bool, email: str, confirmation: str | None) -> None:
        if not active:
            raise UserNotFound()
        if confirmation is not None and email.casefold() != confirmation.strip().casefold():
            raise ConfirmationRequired()

    @staticmethod
    def require_admin_successor(role: str, other_admin: bool) -> None:
        if role == "admin" and not other_admin:
            raise LastAdminRequired()

    @classmethod
    def validate_oauth_registration(cls, email: str, name: str) -> None:
        if (
            not 1 <= len(name) <= 50
            or len(email) > 255
            or not re.fullmatch(cls.EMAIL_PATTERN, email)
        ):
            raise OAuthSignupFailed()
