from app.common.exceptions import DomainError


class InvalidState(DomainError):
    code = "INVALID_TOKEN"
    public_message = "Invalid OAuth state."


class TokenExchangeFailed(DomainError):
    code = "INVALID_TOKEN"
    public_message = "OAuth token exchange failed."


class IncompleteProfile(DomainError):
    code = "INVALID_TOKEN"
    public_message = "OAuth profile payload is incomplete."


class UnverifiedEmail(DomainError):
    code = "INVALID_TOKEN"
    public_message = "OAuth email is not verified."


class ProviderRequestFailed(DomainError):
    code = "OAUTH_PROVIDER_REQUEST_FAILED"


class InvalidConfiguration(DomainError):
    code = "OAUTH_PROVIDER_CONFIG_INVALID"


class ProviderDisabled(DomainError):
    code = "OAUTH_PROVIDER_NOT_ENABLED"


class MissingCallbackParameters(DomainError):
    code = "INVALID_TOKEN"

    def __init__(self, *, provider: str):
        super().__init__(provider=provider)
        self.public_message = f"OAuth callback requires code and state (provider={provider})."
