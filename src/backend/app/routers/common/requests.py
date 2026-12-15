from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, WithJsonSchema

# OpenAPI metadata only. The modules validate these strings.
EmailInput = Annotated[
    str,
    WithJsonSchema({"type": "string", "maxLength": 255, "pattern": r"^[^\s@]+@[^\s@]+\.[^\s@]+$"}),
]
NicknameInput = Annotated[str, WithJsonSchema({"type": "string", "minLength": 2, "maxLength": 50})]
PasswordInput = Annotated[str, WithJsonSchema({"type": "string", "minLength": 8, "maxLength": 24})]


class BillingSetupForm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID = Field(description="Reuse this UUID when retrying the same setup request.")
