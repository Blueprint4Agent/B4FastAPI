import secrets

from app.common.domain.email import Email, InvalidEmail
from app.modules.user.account.exceptions import (
    ConfirmationRequired,
    EmailNotVerified,
    InvalidCredentials,
    LastAdminRequired,
    OAuthSignupFailed,
)
from app.modules.user.common.domain.nickname import Nickname
from app.modules.user.common.exceptions import InvalidNickname, UserNotFound


class UserPolicy:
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
    def require_confirmation(active: bool, email: str, confirmation: Email | None) -> None:
        if not active:
            raise UserNotFound()
        if (
            confirmation is not None
            and email.casefold() != Email.parse(confirmation).value.casefold()
        ):
            raise ConfirmationRequired()

    @staticmethod
    def require_admin_successor(role: str, other_admin: bool) -> None:
        if role == "admin" and not other_admin:
            raise LastAdminRequired()

    @staticmethod
    def oauth_email(email: Email | str) -> Email:
        try:
            return Email.parse(email)
        except InvalidEmail as exc:
            raise OAuthSignupFailed() from exc

    @staticmethod
    def oauth_nickname(name: str) -> Nickname:
        try:
            return Nickname(name)
        except InvalidNickname:
            return Nickname(f"User-{secrets.token_hex(4)}")
