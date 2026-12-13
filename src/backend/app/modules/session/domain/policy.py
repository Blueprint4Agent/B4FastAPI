import hmac

from ..exceptions import InvalidCsrf, InvalidSession


class SessionPolicy:
    @staticmethod
    def refresh_credentials(
        session_id: str | None,
        token: str | None,
        cookie_session_id: str | None,
        cookie_token: str | None,
    ) -> tuple[str, str | None, bool]:
        # Falling back to even one ambient credential requires a valid CSRF proof.
        uses_cookies = (not session_id and bool(cookie_session_id)) or (
            not token and bool(cookie_token)
        )
        return session_id or cookie_session_id or "", token or cookie_token, uses_cookies

    @staticmethod
    def require_refresh(expected: str, supplied: str | None) -> None:
        if not supplied or not supplied.isascii() or not hmac.compare_digest(expected, supplied):
            raise InvalidSession()

    @staticmethod
    def require_csrf(expected: str | None, supplied: str | None) -> None:
        if (
            not expected
            or not supplied
            or not supplied.isascii()
            or len(supplied) > 128
            or not hmac.compare_digest(expected, supplied)
        ):
            raise InvalidCsrf()
