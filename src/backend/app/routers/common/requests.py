from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, PlainSerializer, PlainValidator

from app.common.domain.email import Email
from app.common.domain.text import (
    NICKNAME_MAX_LENGTH,
    NICKNAME_MIN_LENGTH,
    PASSWORD_MAX_LENGTH,
    PASSWORD_MIN_LENGTH,
    normalize_nickname,
)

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
NicknameInput = Annotated[
    str,
    Field(min_length=NICKNAME_MIN_LENGTH, max_length=NICKNAME_MAX_LENGTH),
    BeforeValidator(lambda v: normalize_nickname(v) if isinstance(v, str) else v),
]
PasswordInput = Annotated[
    str, Field(min_length=PASSWORD_MIN_LENGTH, max_length=PASSWORD_MAX_LENGTH)
]


class RequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class BillingSetupForm(RequestModel):
    request_id: UUID = Field(description="Reuse this UUID when retrying the same setup request.")
