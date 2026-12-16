from app.common.exceptions import DomainError


class InvalidSession(DomainError):
    code = "INVALID_TOKEN"


class InvalidCsrf(DomainError):
    code = "CSRF_INVALID"


class MissingRefreshCredentials(InvalidSession):
    public_message = "Refresh token, session_id, and user_id are required."


class InvalidAccessToken(InvalidSession):
    public_message = "Invalid bearer token."
