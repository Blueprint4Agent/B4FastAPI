import os

from pydantic import BaseModel, ConfigDict, Field


class RealtimeConfig(BaseModel):
    model_config = ConfigDict(hide_input_in_errors=True)
    SSE_HEARTBEAT_SECONDS: int = Field(
        default_factory=lambda: int(os.getenv("SSE_HEARTBEAT_SECONDS", "20"))
    )
    SSE_RETRY_MILLIS: int = Field(
        default_factory=lambda: int(os.getenv("SSE_RETRY_MILLIS", "5000"))
    )
