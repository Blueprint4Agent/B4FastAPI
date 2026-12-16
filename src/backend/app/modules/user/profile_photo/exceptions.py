from app.common.exceptions import DomainError


class PhotoOwnerMissing(DomainError):
    code = "USER_NOT_FOUND"


class PhotoTooLarge(DomainError):
    code = "PROFILE_PHOTO_TOO_LARGE"


class PhotoUnavailable(DomainError):
    code = "PROFILE_PHOTO_UNAVAILABLE"


class PhotoNotFound(DomainError):
    code = "PROFILE_PHOTO_NOT_FOUND"


class PhotoConflict(DomainError):
    code = "PROFILE_PHOTO_CONFLICT"


class PhotoUpdateFailed(DomainError):
    code = "PROFILE_UPDATE_FAILED"


class InvalidPhoto(DomainError):
    code = "PROFILE_PHOTO_INVALID"
