from typing import Protocol

from app.modules.admin.common.interface import AdminStatus


class StatusModule(Protocol):
    async def observe(self) -> dict: ...
    def report(
        self, observed: dict, billing: dict, *, enabled: bool, live: bool
    ) -> AdminStatus: ...
