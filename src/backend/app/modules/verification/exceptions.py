from app.common.exceptions import DomainError


class InvalidPasswordCode(DomainError):
    code = "PASSWORD_CHANGE_CODE_INVALID"


class InvalidLink(DomainError):
    code = "INVALID_TOKEN"


class InvalidEmailLink(InvalidLink):
    pass


class InvalidResetLink(InvalidLink):
    pass
