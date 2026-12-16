from app.common.exceptions import DomainError


class DirectoryFailed(DomainError):
    code = "ADMIN_USERS_FAILED"
