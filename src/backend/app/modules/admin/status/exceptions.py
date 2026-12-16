from app.common.exceptions import DomainError


class StatusFailed(DomainError):
    code = "ADMIN_STATUS_FAILED"
