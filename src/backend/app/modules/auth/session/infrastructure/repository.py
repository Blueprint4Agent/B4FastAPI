import json
import secrets
from datetime import timedelta

from redis.exceptions import WatchError

from app.config.runtime import session_config
from app.infrastructure.redis.interface import RedisSource

from ..domain.entity import Session
from ..repository import SessionRepository


def refresh_session_key(session_id: str) -> str:
    return f"refresh_session:{session_id}"


def refresh_user_sessions_key(user_id: int) -> str:
    return f"refresh_user_sessions:{user_id}"


def refresh_csrf_key(session_id: str) -> str:
    return f"refresh_csrf:{session_id}"


class RedisSessionRepository(SessionRepository):
    def __init__(self, client: RedisSource, days: int | None = None):
        self._get_client = client
        self._ttl = timedelta(
            days=session_config.REFRESH_TOKEN_EXPIRE_DAYS if days is None else days
        )

    async def store(self, user_id: int, session_id: str, token: str, remember: bool) -> None:
        redis = await self._get_client()
        ttl = self._ttl
        session_payload = json.dumps(
            {
                "user_id": user_id,
                "refresh_token": token,
                "remember_me": remember,
            }
        )
        await redis.setex(
            refresh_session_key(session_id),
            ttl,
            session_payload,
        )
        await redis.expire(refresh_csrf_key(session_id), ttl)
        await redis.sadd(refresh_user_sessions_key(user_id), session_id)
        await redis.expire(refresh_user_sessions_key(user_id), ttl)

    async def revoke_all(self, user_id: int) -> None:
        redis = await self._get_client()
        session_ids = await redis.smembers(refresh_user_sessions_key(user_id))
        if session_ids:
            session_keys = [
                key
                for session_id in session_ids
                for key in (refresh_session_key(session_id), refresh_csrf_key(session_id))
            ]
            await redis.delete(*session_keys)
        await redis.delete(refresh_user_sessions_key(user_id))

    @staticmethod
    def _deserialize(raw: str | None) -> Session | None:
        if raw is None:
            return None
        try:
            data = json.loads(raw)
        except (TypeError, ValueError):
            return None
        if not isinstance(data, dict):
            return None
        token = data.get("refresh_token")
        user_id = data.get("user_id")
        remember = data.get("remember_me", False)
        if (
            type(user_id) is not int
            or not isinstance(token, str)
            or not token.isascii()
            or not isinstance(remember, bool)
        ):
            return None
        return Session(user_id, token, remember)

    async def find(self, session_id: str) -> Session | None:
        redis = await self._get_client()
        return self._deserialize(await redis.get(refresh_session_key(session_id)))

    async def renew(self, session_id: str, expected: Session) -> bool:
        # Extend the original session only. A concurrent logout must win.
        key = refresh_session_key(session_id)
        redis = await self._get_client()
        for _ in range(8):
            async with redis.pipeline(transaction=True) as pipe:
                try:
                    await pipe.watch(key)
                    if self._deserialize(await pipe.get(key)) != expected:
                        return False
                    pipe.multi()
                    pipe.expire(key, self._ttl)
                    pipe.expire(refresh_csrf_key(session_id), self._ttl)
                    pipe.expire(refresh_user_sessions_key(expected.user_id), self._ttl)
                    results = await pipe.execute()
                    return bool(results[0])
                except WatchError:
                    continue
        return False

    async def csrf(self, session_id: str) -> str | None:
        redis = await self._get_client()
        return await redis.get(refresh_csrf_key(session_id))

    async def get_or_create_csrf(self, session_id: str) -> str | None:
        redis = await self._get_client()
        ttl = await redis.ttl(refresh_session_key(session_id))
        if ttl <= 0:
            return None
        await redis.set(refresh_csrf_key(session_id), secrets.token_urlsafe(32), ex=ttl, nx=True)
        return await self.csrf(session_id)
