from app.common.exceptions import DomainError, InvalidField


class InvalidPasswordCode(DomainError):
    code = "PASSWORD_CHANGE_CODE_INVALID"


class InvalidLink(DomainError):
    code = "INVALID_TOKEN"


class InvalidEmailLink(InvalidLink):
    public_message = "Invalid or expired email verification token."


class InvalidResetLink(InvalidLink):
    public_message = "Invalid or expired password reset token."


class InvalidDeletionCode(DomainError):
    code = "ACCOUNT_DELETE_CODE_INVALID"


class PasswordCodeThrottled(DomainError):
    code = "PASSWORD_CHANGE_CODE_THROTTLED"


class DeletionCodeThrottled(DomainError):
    code = "ACCOUNT_DELETE_CODE_THROTTLED"


class InvalidVerificationCode(InvalidField):
    field = "code"
