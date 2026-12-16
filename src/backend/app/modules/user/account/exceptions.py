from app.common.exceptions import DomainError, InvalidField


class InvalidProfileLocation(InvalidField):
    field = "location"

    def __init__(self):
        super().__init__("Select a supported country and region.")


class ProfileUpdateFailed(DomainError):
    code = "PROFILE_UPDATE_FAILED"


class DirectoryFailed(DomainError):
    code = "ADMIN_USERS_FAILED"


class InvalidKeyboardShortcuts(InvalidField):
    field = "keyboard_shortcuts"
