from ..exceptions import (
    IncompleteProfile,
    InvalidConfiguration,
    InvalidState,
    MissingCallbackParameters,
    ProviderDisabled,
    UnverifiedEmail,
)


class OAuthPolicy:
    @staticmethod
    def require_callback(provider: str, code: str, state: str) -> None:
        if not code or not state:
            raise MissingCallbackParameters(provider=provider)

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

    @staticmethod
    def available(enabled: bool, providers: list[str], errors: list[str]) -> list[str]:
        if not enabled:
            return []
        if errors:
            raise InvalidConfiguration(errors=errors)
        return providers

    @staticmethod
    def require_provider(provider: str, available: list[str]) -> None:
        if provider not in available:
            raise ProviderDisabled(provider=provider)
