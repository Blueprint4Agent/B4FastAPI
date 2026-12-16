from dataclasses import dataclass

from ..exceptions import InvalidInquiryBody, InvalidInquirySubject


@dataclass(frozen=True, slots=True)
class InquirySubject:
    value: str

    def __post_init__(self) -> None:
        if not isinstance(self.value, str) or not 1 <= len(self.value.strip()) <= 160:
            raise InvalidInquirySubject("Subject must be between 1 and 160 characters.")
        object.__setattr__(self, "value", self.value.strip())


@dataclass(frozen=True, slots=True)
class InquiryBody:
    value: str

    def __post_init__(self) -> None:
        if not isinstance(self.value, str) or not 1 <= len(self.value.strip()) <= 4000:
            raise InvalidInquiryBody("Message must be between 1 and 4000 characters.")
        object.__setattr__(self, "value", self.value.strip())
