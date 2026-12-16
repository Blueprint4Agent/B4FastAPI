from app.common.exceptions import DomainError


class InsufficientRole(DomainError):
    code = "INSUFFICIENT_ROLE"


class CredentialOwnerMismatch(DomainError):
    code = "API_KEY_USER_MISMATCH"


class LoginDisabled(DomainError):
    code = "LOGIN_DISABLED"


class EmailDisabled(DomainError):
    code = "EMAIL_DISABLED"


class SessionRequired(DomainError):
    code = "INVALID_TOKEN"


class CredentialsRequired(SessionRequired):
    public_message = "Bearer token or API key is required."
