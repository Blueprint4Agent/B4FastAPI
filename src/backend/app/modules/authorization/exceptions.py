from app.common.exceptions import DomainError


class InsufficientRole(DomainError):
    code = "INSUFFICIENT_ROLE"


class CredentialOwnerMismatch(DomainError):
    code = "API_KEY_USER_MISMATCH"
