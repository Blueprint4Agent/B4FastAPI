import re

from ..exceptions import EmailNotVerified, InvalidCredentials, InvalidRegistration


class UserPolicy:
    EMAIL_PATTERN = r"^[^\s@]+@[^\s@]+\.[^\s@]+$"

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
