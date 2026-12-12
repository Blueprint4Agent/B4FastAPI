from redis.asyncio import Redis

from app.utils.account_verification import consume_email_code

from ..repository import VerificationRepository
from .one_time_token import OneTimeTokens


class RedisVerificationRepository(VerificationRepository):
    def __init__(self, client: Redis, minutes: int, reset_minutes: int):
        self._client = client
        self._email = OneTimeTokens(client, "email_verify", minutes)
        self._reset = OneTimeTokens(client, "password_reset", reset_minutes)

    async def issue(self, user_id: int) -> str:
        return await self._email.issue(user_id)

    async def issue_reset(self, user_id: int) -> str:
        return await self._reset.issue(user_id)

    async def consume_email(self, token: str) -> int | None:
        return await self._email.consume(token)

    async def consume_reset(self, token: str) -> int | None:
        return await self._reset.consume(token)

    async def clear(self, user_id: int) -> None:
        await self._client.delete(
            *(
                f"account_delete:{user_id}:{part}"
                for part in ("challenge", "cooldown", "budget", "failures")
            )
        )
        await self._email.clear(user_id)
        await self._reset.clear(user_id)

    async def consume_password_code(self, user_id: int, code: str) -> bool:
        return await consume_email_code(
            user_id,
            code,
            attempt_limit=5,
            window=600,
            purpose="password_change",
            client=self._client,
        )
