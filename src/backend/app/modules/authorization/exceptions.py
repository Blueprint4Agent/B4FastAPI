from app.common.exceptions import DomainError


class InsufficientRole(DomainError):
    code = "INSUFFICIENT_ROLE"
