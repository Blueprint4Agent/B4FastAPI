from app.common.exceptions import DomainError


class InvalidProfileLocation(ValueError):
    def __init__(self):
        super().__init__("Select a supported country and region.")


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


class ProfileUpdateFailed(DomainError):
    code = "PROFILE_UPDATE_FAILED"


class PasswordCodeSendFailed(DomainError):
    code = "PASSWORD_CHANGE_CODE_SEND_FAILED"


class PasswordChangeFailed(DomainError):
    code = "PASSWORD_CHANGE_FAILED"


class DeletionCodeSendFailed(DomainError):
    code = "ACCOUNT_DELETE_CODE_SEND_FAILED"


class AccountDeletionFailed(DomainError):
    code = "ACCOUNT_DELETE_FAILED"


class DirectoryFailed(DomainError):
    code = "ADMIN_USERS_FAILED"
