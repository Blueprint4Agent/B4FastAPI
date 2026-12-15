import unicodedata
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, PlainSerializer, PlainValidator

from app.common.domain.email import Email


def _normalize_name(value: object) -> object:
    if not isinstance(value, str):
        return value
    # Leave control characters intact for the user policy to reject.
    if any(char.isspace() and unicodedata.category(char) != "Zs" for char in value):
        return value
    return unicodedata.normalize("NFC", " ".join(value.split()))


EmailInput = Annotated[
    Email,
    PlainValidator(
        Email,
        json_schema_input_type=Annotated[
            str, Field(max_length=Email.MAX_LENGTH, pattern=Email.PATTERN)
        ],
    ),
    PlainSerializer(lambda email: email.value, return_type=str),
]
NicknameInput = Annotated[str, Field(min_length=2, max_length=50), BeforeValidator(_normalize_name)]
PasswordInput = Annotated[str, Field(min_length=8, max_length=24)]


class BillingSetupForm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID = Field(description="Reuse this UUID when retrying the same setup request.")
