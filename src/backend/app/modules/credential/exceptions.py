from app.common.exceptions import DomainError


class InvalidCredentials(DomainError):
    code = "INVALID_CREDENTIALS"


class StaleCredential(DomainError):
    code = "PASSWORD_CHANGE_CODE_INVALID"
