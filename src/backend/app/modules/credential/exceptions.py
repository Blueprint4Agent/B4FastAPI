from app.common.exceptions import DomainError


class InvalidCredentials(DomainError):
    code = "INVALID_CREDENTIALS"


class StaleCredential(DomainError):
    code = "PASSWORD_CHANGE_CODE_INVALID"


class InvalidPassword(ValueError):
    """Password policy violation usable by the HTTP form validator."""


class MissingCredential(DomainError):
    code = "USER_NOT_FOUND"
