import hmac

from ..exceptions import InvalidCsrf, InvalidSession


class SessionPolicy:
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
