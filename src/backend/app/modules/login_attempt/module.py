from typing import Never

from .exceptions import Locked, Rejected
from .interface import LoginAttemptModule
from .repository import LoginAttemptRepository


class LoginAttemptModuleImpl(LoginAttemptModule):
    def __init__(self, repository: LoginAttemptRepository, limit: int):
        self._repository = repository
        self._limit = limit

    async def _ensure_allowed(self, ip: str, count: int) -> None:
        if count >= self._limit:
            raise Locked(remaining_seconds=max(0, await self._repository.ttl(ip)))

    async def check(self, ip: str) -> None:
        await self._ensure_allowed(ip, await self._repository.count(ip))

    async def reject(self, ip: str) -> Never:
        count = await self._repository.increment(ip)
        await self._ensure_allowed(ip, count)
        raise Rejected(remaining_attempts=self._limit - count)

    async def reset(self, ip: str) -> None:
        await self._repository.clear(ip)
