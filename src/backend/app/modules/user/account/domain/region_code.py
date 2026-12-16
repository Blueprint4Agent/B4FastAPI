from dataclasses import dataclass

from app.modules.user.account.exceptions import InvalidProfileLocation

from .profile_location import LOCATION_CODES


@dataclass(frozen=True, slots=True)
class RegionCode:
    value: str

    def __post_init__(self) -> None:
        if not isinstance(self.value, str) or self.value not in LOCATION_CODES:
            raise InvalidProfileLocation()

    @classmethod
    def optional(cls, value: str | None) -> "RegionCode | None":
        if value is None:
            return None
        if not isinstance(value, str) or len(value) > 100:
            raise InvalidProfileLocation()
        return cls(value) if value.strip() else None
