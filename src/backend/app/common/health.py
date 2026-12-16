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
    async def read(self, *, email_enabled: bool) -> dict: ...


class IntegrationMonitor(Protocol):
    async def check(
        self, name: str, enabled: bool, probe: Callable[[], Awaitable[None]]
    ) -> dict: ...
