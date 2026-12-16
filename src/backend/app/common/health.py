from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Literal, Protocol


@dataclass(frozen=True, slots=True)
class DependencyCheck:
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
