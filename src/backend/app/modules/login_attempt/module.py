from typing import Never

from .domain.policy import LoginAttemptPolicy
from .exceptions import Locked, Rejected
from .interface import LoginAttemptModule
from .repository import LoginAttemptRepository


class LoginAttemptModuleImpl(LoginAttemptModule):
    def __init__(self, repository: LoginAttemptRepository, limit: int):
        self._repository = repository
        self._policy = LoginAttemptPolicy(limit)

    async def _ensure_allowed(self, ip: str, count: int) -> int:
        remaining = self._policy.remaining(count)
        if not remaining:
            raise Locked(remaining_seconds=max(0, await self._repository.ttl(ip)))
        return remaining

    async def check(self, ip: str) -> None:
        await self._ensure_allowed(ip, await self._repository.count(ip))

    async def reject(self, ip: str) -> Never:
        count = await self._repository.increment(ip)
        remaining = await self._ensure_allowed(ip, count)
        raise Rejected(remaining_attempts=remaining)

    async def reset(self, ip: str) -> None:
        await self._repository.clear(ip)
