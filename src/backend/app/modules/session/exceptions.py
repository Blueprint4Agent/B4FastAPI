from app.common.exceptions import DomainError


class InvalidSession(DomainError):
    code = "INVALID_TOKEN"


class InvalidCsrf(DomainError):
    code = "CSRF_INVALID"


class MissingRefreshCredentials(InvalidSession):
    pass


class InvalidAccessToken(InvalidSession):
    pass
