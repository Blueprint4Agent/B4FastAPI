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


class ConfirmationRequired(DomainError):
    code = "ACCOUNT_DELETE_CONFIRMATION_REQUIRED"


class LastAdminRequired(DomainError):
    code = "LAST_ADMIN_REQUIRED"


class OAuthSignupFailed(DomainError):
    code = "OAUTH_SIGNUP_FAILED"
