from app.common.exceptions import DomainError


class Locked(DomainError):
    code = "ACCOUNT_LOCKED"


class Rejected(DomainError):
    code = "INVALID_CREDENTIALS"
