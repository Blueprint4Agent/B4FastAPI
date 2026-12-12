import json
from datetime import timedelta

from redis.asyncio import Redis

from ..repository import SessionRepository


def refresh_session_key(session_id: str) -> str:
    return f"refresh_session:{session_id}"


def refresh_user_sessions_key(user_id: int) -> str:
    return f"refresh_user_sessions:{user_id}"


def refresh_csrf_key(session_id: str) -> str:
    return f"refresh_csrf:{session_id}"


class RedisSessionRepository(SessionRepository):
    def __init__(self, client: Redis, days: int):
        self._client = client
        self._ttl = timedelta(days=days)

    async def store(self, user_id: int, session_id: str, token: str, remember: bool) -> None:
        redis = self._client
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
        redis = self._client
        session_ids = await redis.smembers(refresh_user_sessions_key(user_id))
        if session_ids:
            session_keys = [
                key
                for session_id in session_ids
                for key in (refresh_session_key(session_id), refresh_csrf_key(session_id))
            ]
            await redis.delete(*session_keys)
        await redis.delete(refresh_user_sessions_key(user_id))
