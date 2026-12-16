from app.common.exceptions import DomainError, InvalidField


class InvalidCredentials(DomainError):
    code = "INVALID_CREDENTIALS"


class StaleCredential(DomainError):
    code = "PASSWORD_CHANGE_CODE_INVALID"


class MissingCredential(DomainError):
    code = "USER_NOT_FOUND"


class InvalidPassword(InvalidField):
    field = "password"
