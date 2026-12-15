from datetime import timedelta

from app.config.runtime import attempts_config
from app.infrastructure.redis.interface import RedisSource

from ..domain.policy import AttemptLimit, LoginAttemptPolicy
from ..repository import LoginAttemptRepository


class RedisLoginAttemptRepository(LoginAttemptRepository):
    def __init__(self, client: RedisSource, minutes: int | None = None):
        self._get_client = client
        self._expiry = timedelta(
            minutes=attempts_config.LOGIN_LOCKED_MINUTES if minutes is None else minutes
        )

    async def count(self, ip: str) -> int:
        redis = await self._get_client()
        return int(await redis.get(f"login_fail:{ip}") or 0)

    async def ttl(self, ip: str) -> int:
        redis = await self._get_client()
        return await redis.ttl(f"login_fail:{ip}")

    async def increment(self, ip: str) -> int:
        key = f"login_fail:{ip}"
        redis = await self._get_client()
        count = await redis.incr(key)
        if count == 1:
            await redis.expire(key, self._expiry)
        return count

    async def clear(self, ip: str) -> None:
        redis = await self._get_client()
        await redis.delete(f"login_fail:{ip}")


def provide_attempt_policy() -> AttemptLimit:
    return LoginAttemptPolicy(limit=attempts_config.LOGIN_FAILED_LIMIT)
