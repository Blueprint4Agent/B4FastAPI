from app.common.exceptions import DomainError


class IdentityConflict(DomainError):
    code = "OAUTH_IDENTITY_CONFLICT"
