from app.common.exceptions import DomainError, InvalidField


class InvalidAPIKeyName(InvalidField):
    field = "name"

    def __init__(self):
        super().__init__("API key name must be between 1 and 100 characters after trimming.")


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
