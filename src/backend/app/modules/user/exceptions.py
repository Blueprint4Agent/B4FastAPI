from app.common.exceptions import DomainError


class InvalidCredentials(DomainError):
    code = "INVALID_CREDENTIALS"


class EmailNotVerified(DomainError):
    code = "EMAIL_NOT_VERIFIED"


class DuplicateEmail(DomainError):
    code = "EMAIL_ALREADY_EXISTS"


class InvalidRegistration(DomainError):
    code = "SIGNUP_FAILED"


class UserNotFound(DomainError):
    code = "USER_NOT_FOUND"
