from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class BillingSetupForm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID = Field(description="Reuse this UUID when retrying the same setup request.")


class BillingSetupResponse(BaseModel):
    id: str
    url: str
