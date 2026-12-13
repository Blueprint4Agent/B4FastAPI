from app.common.exceptions import DomainError


class InvalidState(DomainError):
    code = "INVALID_TOKEN"


class TokenExchangeFailed(DomainError):
    code = "INVALID_TOKEN"


class IncompleteProfile(DomainError):
    code = "INVALID_TOKEN"


class UnverifiedEmail(DomainError):
    code = "INVALID_TOKEN"


class ProviderRequestFailed(DomainError):
    code = "OAUTH_PROVIDER_REQUEST_FAILED"
