import secrets

from redis.asyncio import Redis

from app.utils.account_verification import consume_email_code

from ..repository import VerificationRepository
from .email_token import store_token


class RedisVerificationRepository(VerificationRepository):
    def __init__(self, client: Redis, minutes: int):
        self._minutes = minutes
        self._client = client

    async def issue(self, user_id: int) -> str:
        token = secrets.token_urlsafe(32)
        await store_token(self._client, user_id, token, self._minutes)
        return token

    async def consume_password_code(self, user_id: int, code: str) -> bool:
        return await consume_email_code(
            user_id,
            code,
            attempt_limit=5,
            window=600,
            purpose="password_change",
            client=self._client,
        )
