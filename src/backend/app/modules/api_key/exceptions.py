from app.common.exceptions import DomainError


class APIKeyError(DomainError):
    pass


class InvalidAPIKey(APIKeyError):
    code = "API_KEY_INVALID"


class KeyNotFound(APIKeyError):
    code = "API_KEY_NOT_FOUND"


class DuplicateKeyName(APIKeyError):
    code = "API_KEY_NAME_ALREADY_EXISTS"


class KeyCreationFailed(APIKeyError):
    code = "API_KEY_CREATE_FAILED"
