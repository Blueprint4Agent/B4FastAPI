from collections.abc import Awaitable, Callable
from typing import Literal, Protocol

from pydantic import BaseModel


class DependencyCheck(BaseModel):
    status: Literal["ok", "failed", "timeout"]
    latency_ms: float


class DependencyProbe(Protocol):
    async def __call__(self) -> dict[str, DependencyCheck]: ...


class StatusProbe(Protocol):
    async def read(
        self,
        *,
        email_enabled: bool,
        billing_enabled: bool,
        billing_probe: Callable[[], Awaitable[None]],
    ) -> dict: ...
