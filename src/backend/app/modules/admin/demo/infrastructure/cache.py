import asyncio
from collections.abc import Awaitable, Callable
from time import monotonic
from typing import TypeVar, cast

from ..domain.ports import DemoCache
from ..exceptions import DemoFailed

DemoSnapshot = TypeVar("DemoSnapshot")


class AdminDemoSnapshots(DemoCache):
    """Only sanitized data is retained; coalesce public traffic per process."""

    def __init__(self) -> None:
        self.cache: dict[str, tuple[float, object]] = {}
        self.pending: dict[str, asyncio.Task] = {}

    async def get(self, key: str, load: Callable[[], Awaitable[DemoSnapshot]]) -> DemoSnapshot:
        cached = self.cache.get(key)
        if cached and monotonic() - cached[0] < 30:
            return cast(DemoSnapshot, cached[1])
        task = self.pending.get(key)
        if task is None or task.done():

            async def run() -> DemoSnapshot:
                result = await asyncio.wait_for(load(), timeout=7)
                self.cache[key] = (monotonic(), result)
                return result

            task = asyncio.create_task(run())
            self.pending[key] = task
        try:
            return await asyncio.wait_for(asyncio.shield(task), 8)
        except Exception:
            raise DemoFailed() from None

    async def reset(self) -> None:
        tasks = list(self.pending.values())
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        self.pending.clear()
        self.cache.clear()
