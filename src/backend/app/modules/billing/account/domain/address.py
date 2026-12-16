from dataclasses import dataclass, fields

from app.modules.billing.account.exceptions import InvalidAddress


@dataclass(frozen=True, slots=True)
class Address:
    country: str = ""
    city: str = ""
    state: str = ""
    line1: str = ""
    line2: str = ""
    postal_code: str = ""

    def __post_init__(self) -> None:
        for name, limit in (
            ("country", 2),
            ("city", 100),
            ("state", 100),
            ("line1", 200),
            ("line2", 200),
            ("postal_code", 20),
        ):
            value = getattr(self, name)
            if not isinstance(value, str) or len(value.strip()) > limit:
                raise InvalidAddress(name, f"Use at most {limit} characters.")
            object.__setattr__(self, name, value.strip())
        if self.country and not (
            len(self.country) == 2
            and self.country.isascii()
            and self.country.isalpha()
            and self.country.isupper()
        ):
            raise InvalidAddress("country", "Use a two-letter uppercase country code.")

    @classmethod
    def from_mapping(cls, values: dict[str, str]) -> "Address":
        if not isinstance(values, dict) or values.keys() - {item.name for item in fields(cls)}:
            raise InvalidAddress("", "Invalid billing address fields.")
        return cls(**values)
