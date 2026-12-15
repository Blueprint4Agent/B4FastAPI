from app.common.exceptions import DomainError


class AdminError(DomainError):
    pass


class DemoDisabled(AdminError):
    code = "ADMIN_DEMO_DISABLED"


class DemoFailed(AdminError):
    code = "ADMIN_DEMO_FAILED"


class StatusFailed(AdminError):
    code = "ADMIN_STATUS_FAILED"
