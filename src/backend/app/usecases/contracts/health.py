from typing import Literal

from pydantic import BaseModel


class HealthCheckResult(BaseModel):
    status: Literal["ok"]


class ReadinessResponse(BaseModel):
    status: Literal["ok", "degraded"]
    checks: dict[str, str]
