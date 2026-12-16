from app.common.exceptions import DomainError


class DemoDisabled(DomainError):
    code = "ADMIN_DEMO_DISABLED"


class DemoFailed(DomainError):
    code = "ADMIN_DEMO_FAILED"
