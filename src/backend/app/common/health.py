from typing import Literal, Protocol

from pydantic import BaseModel


class DependencyCheck(BaseModel):
    status: Literal["ok", "failed", "timeout"]
    latency_ms: float


class DependencyProbe(Protocol):
    async def __call__(self) -> dict[str, DependencyCheck]: ...
