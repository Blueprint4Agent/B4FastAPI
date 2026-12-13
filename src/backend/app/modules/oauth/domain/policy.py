from ..exceptions import IncompleteProfile, InvalidState, UnverifiedEmail


class OAuthPolicy:
    @staticmethod
    def require_state(expected: str, actual: str | None) -> None:
        if expected != actual or expected not in ("google", "github"):
            raise InvalidState()

    @staticmethod
    def require_identity(identifier: str, email: str, verified: bool) -> None:
        if not identifier or len(identifier) > 255 or not email or len(email) > 255:
            raise IncompleteProfile()
        if not verified:
            raise UnverifiedEmail()

    @staticmethod
    def github_email(addresses: list[tuple[str, bool, bool]]) -> str:
        fallback = ""
        for email, primary, verified in addresses:
            if email and verified:
                if primary:
                    return email
                fallback = fallback or email
        return fallback
