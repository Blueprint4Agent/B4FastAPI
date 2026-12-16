from app.common.exceptions import DomainError, InvalidField


class UserNotFound(DomainError):
    code = "USER_NOT_FOUND"


class InvalidNickname(InvalidField):
    field = "name"

    def __init__(self):
        super().__init__(
            "Use 2–50 characters with at least one letter or digit. "
            "Only spaces, underscores, hyphens, periods and apostrophes are also allowed."
        )
