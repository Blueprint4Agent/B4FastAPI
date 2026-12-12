from app.common.exceptions import DomainError


class InvalidPasswordCode(DomainError):
    code = "PASSWORD_CHANGE_CODE_INVALID"
